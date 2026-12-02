/* QQ onboarding shared by settings and quick setup. No credentials in the UI. */
import { api } from "./api.js";

export function mountQQBinding(root, { onSuccess, onManual }) {
  root.innerHTML = `<div class="qq-bind">
    <p class="qq-bind-hint">使用手机 QQ 扫码，在手机上确认绑定机器人</p>
    <div class="qq-bind-code"><span class="spinner" aria-hidden="true"></span></div>
    <div class="qq-bind-status" role="status" aria-live="polite">正在获取二维码…</div>
    <div class="qq-bind-actions">
      <button type="button" class="btn-text qq-bind-retry" hidden>重试</button>
      <button type="button" class="btn-text qq-bind-manual">手动配置</button>
    </div>
  </div>`;
  const code = root.querySelector(".qq-bind-code");
  const status = root.querySelector(".qq-bind-status");
  const retry = root.querySelector(".qq-bind-retry");
  const manual = root.querySelector(".qq-bind-manual");
  let disposed = false, generation = 0, sid = "", timer, deadlineTimer, deadline;
  let requestController = null;
  const active = gen => !disposed && gen === generation && root.isConnected;
  const cancel = id => {
    if (id) void api.post("/api/accounts/qq/qr/cancel", { session_id: id }).catch(() => {});
  };
  function stop() {
    generation++;
    clearTimeout(timer);
    clearTimeout(deadlineTimer);
    requestController?.abort();
    requestController = null;
    cancel(sid);
    sid = "";
  }
  function dispose() {
    if (disposed) return;
    disposed = true;
    stop();
    observer.disconnect();
  }
  function fail(message, expired = false) {
    stop();
    status.textContent = message;
    code.classList.add("qq-bind-inactive");
    retry.textContent = expired ? "重新获取" : "重试";
    retry.hidden = false;
  }
  function renderCode(src) {
    if (!src) return;
    if (code.querySelector("img")?.getAttribute("src") === src) return;
    const img = document.createElement("img");
    img.src = src;
    img.alt = "QQ 机器人绑定二维码";
    img.width = img.height = 200;
    code.replaceChildren(img);
    code.classList.remove("qq-bind-inactive");
  }
  async function poll(gen) {
    if (!active(gen)) return;
    if (Date.now() >= deadline) { fail("等待已超时，请重新获取二维码", true); return; }
    const controller = new AbortController();
    requestController = controller;
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(`${window.PAWZOCHAT_BASE || ""}/api/accounts/qq/qr/poll`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sid }), signal: controller.signal,
      });
      const data = await response.json();
      if (!active(gen)) return;
      renderCode(data.qr_image);
      if (data.status === "confirmed") {
        clearTimeout(deadlineTimer);
        code.replaceChildren();
        const mark = document.createElement("span");
        mark.className = "qq-bind-success ri-check-line";
        mark.setAttribute("aria-hidden", "true");
        code.appendChild(mark);
        status.textContent = "绑定成功";
        manual.hidden = true;
        timer = setTimeout(() => { if (active(gen)) onSuccess(data); }, 800);
        return;
      }
      if (["expired", "cancelled", "error"].includes(data.status) || !response.ok) {
        fail(data.error || "连接未完成，请重试", data.status === "expired");
        return;
      }
      status.textContent = data.error || ({
        waiting: "请使用手机 QQ 扫码", saving: "正在保存…",
      }[data.status] || "正在连接…");
    } catch (_) {
      if (!active(gen)) return;
      status.textContent = "连接暂时中断，正在重试…";
    } finally {
      clearTimeout(timeout);
      if (requestController === controller) requestController = null;
    }
    if (active(gen)) timer = setTimeout(() => poll(gen), 2000);
  }
  async function start() {
    stop();
    const gen = generation;
    deadline = Date.now() + 5 * 60 * 1000;
    deadlineTimer = setTimeout(() => {
      if (active(gen)) fail("等待已超时，请重新获取二维码", true);
    }, 5 * 60 * 1000);
    retry.hidden = true;
    code.classList.remove("qq-bind-inactive");
    code.innerHTML = '<span class="spinner" aria-hidden="true"></span>';
    status.textContent = "正在获取二维码…";
    try {
      // Let start finish after dismissal so its returned session can be cancelled.
      const res = await api.post("/api/accounts/qq/qr/start", {});
      if (!active(gen)) { cancel(res.data?.session_id); return; }
      if (res.status >= 400 || !res.data?.session_id || !res.data?.qr_image) {
        cancel(res.data?.session_id);
        fail(res.data?.error || "获取二维码失败，请重试");
        return;
      }
      sid = res.data.session_id;
      renderCode(res.data.qr_image);
      status.textContent = "请使用手机 QQ 扫码";
      timer = setTimeout(() => poll(gen), 2000);
    } catch (_) {
      if (active(gen)) fail("获取二维码失败，请检查网络后重试");
    }
  }
  retry.addEventListener("click", start);
  manual.addEventListener("click", () => { dispose(); onManual(); });
  const observer = new MutationObserver(() => { if (!root.isConnected) dispose(); });
  observer.observe(document.body, { childList: true, subtree: true });
  void start();
  return dispose;
}
