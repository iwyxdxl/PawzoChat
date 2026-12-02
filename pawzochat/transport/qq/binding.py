"""QQ Bot QR onboarding. Temporary secrets never leave the Python backend.

Protocol: Tencent qqbot-agent-sdk onboard (create_bind_task / poll_bind_result).
HTTP runs outside the state lock; cancellation and account commits are serialized.
"""
from __future__ import annotations

import base64
import secrets
import threading
import time
from dataclasses import dataclass, field, replace
from urllib.parse import urlencode

import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class BindError(Exception):
    def __init__(self, message, *, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def _post(endpoint, body):
    try:
        response = requests.post(f"https://q.qq.com/lite/{endpoint}", json=body, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException:
        raise BindError("连接暂时中断，正在重试…", retryable=True) from None
    except ValueError:
        raise BindError("扫码服务响应异常，请重试") from None
    if not isinstance(data, dict) or data.get("retcode") != 0 or not isinstance(data.get("data"), dict):
        raise BindError("扫码服务暂不可用，请重试")
    return data["data"]


def create_task():
    key = secrets.token_bytes(32)
    data = _post("create_bind_task", {"key": base64.b64encode(key).decode()})
    task = data.get("task_id")
    if not isinstance(task, str) or not task:
        raise BindError("获取二维码失败，请重试")
    url = "https://q.qq.com/qqbot/openclaw/connect.html?" + urlencode({"task_id": task, "_wv": "2"})
    return task, key, url


@dataclass
class Binding:
    created: float = field(default_factory=time.monotonic)
    task: str = ""
    key: bytes = field(default=b"", repr=False)
    qr_url: str = field(default="", repr=False)
    result: dict = field(default_factory=lambda: {"status": "waiting"})
    credentials: dict | None = field(default=None, repr=False)
    busy: bool = False
    next_poll: float = 0
    timer: threading.Timer | None = None

    def wire(self):
        data = dict(self.result)
        if data["status"] == "waiting" and self.qr_url:
            data["qr_url"] = self.qr_url
        return data


class QQBindingService:
    TTL = 300

    def __init__(self, app):
        self.app = app
        self._lock = threading.RLock()
        self._sessions: dict[str, Binding] = {}
        self._deleted: dict[str, float] = {}
        self._closed = False

    def _finish(self, session, result):
        session.credentials = None
        session.key = b""
        session.task = ""
        session.qr_url = ""
        session.result = result

    def _expire(self, sid):
        with self._lock:
            session = self._sessions.pop(sid, None)
            if session:
                self._finish(session, {"status": "expired", "error": "等待已超时，请重新获取二维码"})

    def _live(self, session):
        return (not self._closed and time.monotonic() - session.created < self.TTL
                and session.result["status"] in {"waiting", "saving"})

    def start(self):
        with self._lock:
            if self._closed:
                raise BindError("程序正在关闭")
            if len(self._sessions) >= 64:
                raise BindError("扫码任务过多，请稍后重试")
            self._deleted = {k: t for k, t in self._deleted.items() if time.monotonic() - t < self.TTL}
            sid = secrets.token_urlsafe(32)
            session = Binding(busy=True)
            self._sessions[sid] = session
            session.timer = threading.Timer(self.TTL, self._expire, args=(sid,))
            session.timer.daemon = True
            session.timer.start()
        try:
            task, key, url = create_task()
            with self._lock:
                if not self._live(session):
                    raise BindError("扫码已取消，请重新开始")
                session.task, session.key, session.busy = task, key, False
                session.qr_url = url
            return {"session_id": sid, "qr_url": url, "status": "waiting"}
        except Exception:
            self.cancel(sid)
            raise

    def cancel(self, sid):
        with self._lock:
            session = self._sessions.pop(sid, None)
            if session:
                if session.timer:
                    session.timer.cancel()
                if session.result["status"] != "confirmed":
                    self._finish(session, {"status": "cancelled"})

    def account_deleted(self, bot_id):
        # Called before taking the account lock: same lock order as commit.
        with self._lock:
            self._deleted[bot_id] = time.monotonic()

    def shutdown(self):
        with self._lock:
            self._closed = True
            for sid in list(self._sessions):
                self.cancel(sid)

    def poll(self, sid):
        with self._lock:
            session = self._sessions.get(sid)
            if session is None:
                return {"status": "expired", "error": "等待已超时，请重新获取二维码"}
            if not self._live(session):
                if session.result["status"] in {"waiting", "saving"}:
                    self._finish(session, {"status": "expired", "error": "等待已超时，请重新获取二维码"})
                return session.wire()
            if session.busy or time.monotonic() < session.next_poll:
                return session.wire()
            session.busy = True
            task, key = session.task, session.key
            credentials = session.credentials
        try:
            if credentials is None:
                data = _post("poll_bind_result", {"task_id": task})
                status = data.get("status")
                if type(status) is not int or status not in (0, 1, 2, 3):
                    raise BindError("扫码服务响应异常，请重试")
                if status == 3:
                    task, key, url = create_task()
                    with self._lock:
                        if self._live(session):
                            session.task, session.key = task, key
                            session.qr_url = url
                            session.result = {"status": "waiting"}
                    return session.wire()
                if status != 2:
                    with self._lock:
                        if self._live(session):
                            # PENDING is also returned before anyone scans. It is
                            # a pending task, not evidence of a scanned QR code.
                            session.result = {"status": "waiting"}
                    return session.wire()
                try:
                    raw = base64.b64decode(data["bot_encrypt_secret"], validate=True)
                    secret = AESGCM(key).decrypt(raw[:12], raw[12:], None).decode("utf-8")
                    app_id = str(data["bot_appid"])
                    if not app_id.isdigit() or not secret:
                        raise ValueError()
                except Exception:
                    raise BindError("绑定凭据无效，请重新扫码") from None
                with self._lock:
                    if not self._live(session):
                        return session.wire()
                    session.credentials = {"app_id": app_id, "app_secret": secret}
                    session.key, session.task = b"", ""
                    session.qr_url = ""
                    session.result = {"status": "saving"}
                    return session.wire()
            channel = self.app.channel_registry.get("qq")
            try:
                account = channel.validate_and_create(credentials)
            except Exception:
                raise BindError("QQ 凭据校验失败，请重试或使用手动配置") from None
            with self._lock:
                if not self._live(session):
                    return session.wire()
                if self._deleted.get(account.bot_id, 0) >= session.created:
                    raise BindError("该账号刚刚被删除，请重新扫码")
                result = self._commit(account, channel)
                self._finish(session, result)
                return dict(result)
        except BindError as exc:
            with self._lock:
                if self._live(session):
                    if exc.retryable:
                        session.result = {"status": "waiting", "retryable": True, "error": str(exc)}
                    else:
                        self._finish(session, {"status": "error", "error": str(exc)})
                return session.wire()
        except Exception:
            with self._lock:
                if self._live(session):
                    self._finish(session, {"status": "error", "error": "绑定未完成，请重试或使用手动配置"})
                return session.wire()
        finally:
            with self._lock:
                session.busy = False
                session.next_poll = time.monotonic() + 2

    def _commit(self, account, channel):
        with self.app._accounts_lock:
            existing = next((a for a in self.app.accounts if a.bot_id == account.bot_id), None)
            if existing:
                if existing.channel_type != "qq":
                    raise BindError("该账号 ID 已被其他通道使用")
                if (existing.extra or {}).get("sandbox"):
                    raise BindError("该机器人已使用沙箱配置，请使用手动配置处理")
                extra = {**(existing.extra or {}), **account.extra}
                changed = extra != existing.extra
                if changed:
                    updated = replace(existing, extra=extra)
                    # Persist first: a failed write leaves the live account untouched.
                    self.app._auth_manager.update_account(updated)
                    channel.stop_account(existing.bot_id)
                    existing.extra = extra
                if changed or not channel.is_online(existing.bot_id):
                    channel.start_account(existing)
            else:
                self.app._auth_manager._add_and_save(account)
                self.app._start_account(account)
            return {"status": "confirmed", "bot_id": account.bot_id, "existing": existing is not None}
