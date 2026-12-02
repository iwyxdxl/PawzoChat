"""Synchronize bundled models while preserving user-owned entries."""

from copy import deepcopy
from urllib.parse import urlsplit


def sync_all_model_presets(config: dict) -> bool:
    from pawzochat.llm.manager import PROVIDER_PRESETS, PRESET_MODELS
    from pawzochat.image.manager import IMAGE_PROVIDER_PRESETS, IMAGE_PRESET_MODELS
    from pawzochat.voice.manager import VOICE_PROVIDER_PRESETS, VOICE_PRESET_MODELS

    changed = False
    for section, providers, models in (
        ("llm_providers", PROVIDER_PRESETS, PRESET_MODELS),
        ("image_providers", IMAGE_PROVIDER_PRESETS, IMAGE_PRESET_MODELS),
        ("voice_providers", VOICE_PROVIDER_PRESETS, VOICE_PRESET_MODELS),
    ):
        if sync_preset_models(config.get(section, {}), providers, models):
            changed = True
    return changed


def sync_preset_models(providers: dict, presets: dict, catalog: dict) -> bool:
    changed = False
    for cfg in providers.values():
        preset = match_provider_preset(cfg, presets)
        bundled = catalog.get(preset, [])
        known_ids = {m["id"] for m in bundled}
        previous = cfg.get("models") or []
        custom = []
        for model in previous:
            source = model.get("source") or (
                "preset" if model["id"] in known_ids else "custom"
            )
            if source == "custom" or preset is None:
                custom.append({**model, "source": source})
        custom_ids = {m["id"] for m in custom}
        models = [
            {**deepcopy(m), "source": "preset"}
            for m in bundled if m["id"] not in custom_ids
        ] + custom
        if models != previous:
            cfg["models"] = models
            changed = True
    return changed


def match_provider_preset(cfg: dict, presets: dict) -> str | None:
    preset = cfg.get("preset")
    if preset in presets:
        return preset
    base_url = cfg.get("base_url", "").strip()
    if not base_url:
        return None
    address = _normalize_base_url(base_url)
    for name, info in presets.items():
        urls = [info["base_url"], *info.get("base_url_aliases", [])]
        if any(url and _normalize_base_url(url) == address for url in urls):
            return name
    return None


def _normalize_base_url(url: str) -> tuple[str, str, str]:
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    # Providers commonly document both the API root and its versioned URL.
    if path in ("/v1", "/v1beta"):
        path = ""
    return parts.scheme.lower(), parts.netloc.lower(), path
