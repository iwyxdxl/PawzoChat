# PawzoChat - Human-like, versatile, extensible AI companion engine
# Copyright (C) 2026  iwyxdxl
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Image provider registry, factory, and preset definitions.

Routing model: ``type`` is per-model, not per-provider. A single relay can
host both ``gpt-image-2`` (OpenAI image API) and a Gemini chat-mode model;
each model entry carries its own ``type`` and is dispatched independently
when ``ImageManager.get_provider_for_model`` is called. If an entry omits
``type``, it falls back to the preset's ``default_model_type``.
"""

from __future__ import annotations

import logging

from pawzochat.core.model_presets import match_provider_preset
from pawzochat.image.base import ImageProvider
from pawzochat.image.providers.gemini_chat_image import GeminiChatImageProvider
from pawzochat.image.providers.gemini_image import GeminiImageProvider
from pawzochat.image.providers.novelai_image import NovelAIImageProvider
from pawzochat.image.providers.openai_image import OpenAIImageProvider

logger = logging.getLogger(__name__)

IMAGE_PROVIDER_PRESETS: dict[str, dict] = {
    "pawapi": {
        "name": "PawAPI (推荐)",
        "default_name": "PawAPI",
        "base_url": "https://paw.v1chat.cc/v1",
        "default_model_type": "openai_image",
        "endpoint_path": "/images/generations",
    },
    "openai": {
        "name": "OpenAI",
        "default_name": "OpenAI Image",
        "base_url": "https://api.openai.com/v1",
        "default_model_type": "openai_image",
        "endpoint_path": "/images/generations",
    },
    "google": {
        "name": "Google NanoBanana",
        "default_name": "NanoBanana",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model_type": "gemini_image",
        "endpoint_path": "/models/{model}:generateContent",
    },
    "novelai": {
        "name": "NovelAI",
        "default_name": "NovelAI",
        "base_url": "https://image.novelai.net",
        "default_model_type": "novelai_image",
        "endpoint_path": "/ai/generate-image",
    },
}

IMAGE_PRESET_MODELS: dict[str, list[dict]] = {
    "pawapi": [
        # Relay IDs verified against https://paw.v1chat.cc/v1/models on 2026-11-12.
        # Live generation verified for this relay alias; upstream Sunburst/Flare IDs have no channel.
        {"id": "gpt-image-2.5", "name": "GPT Image 2.5", "type": "openai_image"},
        {"id": "gpt-image-2", "name": "GPT Image 2", "type": "openai_image"},
        {"id": "gemini-3.1-flash-image-preview", "name": "Nano Banana 2", "type": "gemini_chat_image"},
        {"id": "gemini-2.5-flash-image-preview", "name": "Nano Banana", "type": "gemini_chat_image"},
        {"id": "gemini-3-pro-image-preview", "name": "Nano Banana Pro", "type": "gemini_chat_image"},
    ],
    "openai": [
        # https://developers.openai.com/api/docs/models (verified 2026-12-03).
        {"id": "gpt-image-2.6-sunburst", "name": "GPT Image 2.6 Sunburst", "type": "openai_image"},
        {"id": "gpt-image-2.6-flare", "name": "GPT Image 2.6 Flare", "type": "openai_image"},
        {"id": "gpt-image-2.5-sunburst", "name": "GPT Image 2.5 Sunburst", "type": "openai_image"},
        {"id": "gpt-image-2.5-flare", "name": "GPT Image 2.5 Flare", "type": "openai_image"},
        # GPT Image 2 retires on 2027-02-10.
        # https://developers.openai.com/api/docs/deprecations
        {"id": "gpt-image-2", "name": "GPT Image 2", "type": "openai_image"},
    ],
    "google": [
        # https://aistudio.google.com/docs/image-generation (verified 2026-11-12).
        # Preview IDs retired on 2026-06-25; use the stable IDs directly.
        {"id": "gemini-nano-banana-2.1", "name": "Nano Banana 2.1", "type": "gemini_image"},
        {"id": "gemini-3.1-flash-lite-image", "name": "Nano Banana 2 Lite", "type": "gemini_image"},
        {"id": "gemini-3.1-flash-image", "name": "Nano Banana 2", "type": "gemini_image"},
        {"id": "gemini-3-pro-image", "name": "Nano Banana Pro", "type": "gemini_image"},
        {"id": "gemini-2.5-flash-image", "name": "NanoBanana", "type": "gemini_image"},
    ],
    "novelai": [
        # IDs verified in https://novelai.net/image on 2026-11-12.
        # https://docs.novelai.net/en/image/models/
        {"id": "nai-diffusion-5-full", "name": "NAI Diffusion v5 Full", "type": "novelai_image"},
        {"id": "nai-diffusion-5-curated", "name": "NAI Diffusion v5 Curated", "type": "novelai_image"},
        {"id": "nai-diffusion-4-5-full", "name": "NAI Diffusion v4.5 Full", "type": "novelai_image"},
        {"id": "nai-diffusion-4-5-curated", "name": "NAI Diffusion v4.5 Curated", "type": "novelai_image"},
        {"id": "nai-diffusion-4-full", "name": "NAI Diffusion v4 Full", "type": "novelai_image"},
        {"id": "nai-diffusion-4-curated-preview", "name": "NAI Diffusion v4 Curated", "type": "novelai_image"},
        {"id": "nai-diffusion-3", "name": "NAI Diffusion v3", "type": "novelai_image"},
        {"id": "nai-diffusion-furry-3", "name": "NAI Diffusion Furry v3", "type": "novelai_image"},
    ],
}

IMAGE_PROVIDER_CLASSES: dict[str, type[ImageProvider]] = {
    "openai_image": OpenAIImageProvider,
    "gemini_image": GeminiImageProvider,
    "gemini_chat_image": GeminiChatImageProvider,
    "novelai_image": NovelAIImageProvider,
}

# Type options surfaced in the model add/edit sheet. All four are exposed to
# every preset — a custom relay may host any combination, and even a "preset"
# provider could conceivably grow a model that needs a different mode in the
# future. Frontend uses these for the dropdown options.
MODEL_TYPE_OPTIONS: list[dict] = [
    {
        "value": "openai_image",
        "label": "OpenAI 图片接口（/images/generations）",
        "endpoint_path": "/images/generations",
    },
    {
        "value": "gemini_chat_image",
        "label": "Gemini 聊天接口（/chat/completions，中转 NanoBanana）",
        "endpoint_path": "/chat/completions",
    },
    {
        "value": "gemini_image",
        "label": "Gemini 原生（/v1beta/models/{model}:generateContent）",
        "endpoint_path": "/models/{model}:generateContent",
    },
    {
        "value": "novelai_image",
        "label": "NovelAI（/ai/generate-image）",
        "endpoint_path": "/ai/generate-image",
    },
]

VALID_MODEL_TYPES: set[str] = {opt["value"] for opt in MODEL_TYPE_OPTIONS}


def _preset_default_type(preset: str | None) -> str:
    info = IMAGE_PROVIDER_PRESETS.get(preset)
    return info["default_model_type"] if info else "openai_image"


def resolve_model_type(provider_cfg: dict, model_entry: dict) -> str:
    """Pick the type for one model: ``model.type`` or the preset default."""
    return model_entry.get("type") or _preset_default_type(
        match_provider_preset(provider_cfg, IMAGE_PROVIDER_PRESETS),
    )


def resolve_base_url(provider_cfg: dict) -> str:
    preset = provider_cfg.get("preset", "custom")
    info = IMAGE_PROVIDER_PRESETS.get(preset)
    return info["base_url"] if info else provider_cfg.get("base_url", "")


def ensure_image_models_list(provider_cfg: dict) -> list[dict]:
    """Return the models list with each entry's type resolved (for API output)."""
    return [
        {
            "id": m.get("id", ""),
            "name": m.get("name", m.get("id", "")),
            "type": resolve_model_type(provider_cfg, m),
            "source": m.get("source", "custom"),
        }
        for m in (provider_cfg.get("models") or [])
    ]


class ImageManager:
    """Resolve image providers per (provider_name, model_id) at call time.

    Instances are constructed on demand rather than at startup. Image
    generation calls are slow (seconds to minutes), so the per-call class
    instantiation cost is negligible — and pay-as-you-go avoids the bookkeeping
    of caching one provider class per model.
    """

    def __init__(self):
        self._providers_cfg: dict[str, dict] = {}

    def init_from_config(self, providers_cfg: dict):
        """Stash the image_providers config section. No instantiation up front."""
        self._providers_cfg = providers_cfg or {}

    def get_provider_for_model(
        self, name: str, model_id: str,
    ) -> ImageProvider | None:
        """Build (or return None) the right provider class for one model.

        Returns ``None`` when the provider is unknown, has no API key, the
        model isn't registered, or the resolved type maps to no class.
        """
        cfg = self._providers_cfg.get(name)
        if cfg is None or not cfg.get("api_key"):
            return None

        model_entry = next(
            (m for m in (cfg.get("models") or []) if m.get("id") == model_id),
            None,
        )
        if model_entry is None:
            return None

        ptype = resolve_model_type(cfg, model_entry)
        cls = IMAGE_PROVIDER_CLASSES.get(ptype)
        if cls is None:
            logger.warning(
                "不支持的生图 type: %s (provider=%s model=%s)", ptype, name, model_id,
            )
            return None

        return cls(base_url=resolve_base_url(cfg), api_key=cfg["api_key"])

    def get_model_type(self, name: str, model_id: str) -> str | None:
        """Resolve the backend type for a (provider_name, model_id) pair.

        Returns the type string (e.g. ``"novelai_image"``) without instantiating
        the provider class. Used by ``ChatService`` to branch system guidance
        per backend.
        """
        cfg = self._providers_cfg.get(name)
        if cfg is None:
            return None
        model_entry = next(
            (m for m in (cfg.get("models") or []) if m.get("id") == model_id),
            None,
        )
        if model_entry is None:
            return None
        return resolve_model_type(cfg, model_entry)

    @property
    def available_providers(self) -> list[str]:
        return list(self._providers_cfg.keys())
