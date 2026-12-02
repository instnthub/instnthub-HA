"""The scanned house: 3D models and the devices placed in them.

Files live in `<config>/instnt_hub/house/`, never in `www/`: anything under
`/local/` is readable without logging in, and a floor plan shows where the
locks and cameras are. Inside the config folder the files are part of a
Home Assistant backup.

Dashboard cards can't send a token with a model request, so the card asks
for a short-lived signed path (`auth/sign_path`) every time it loads.
"""

from __future__ import annotations

import re
from pathlib import Path

from aiohttp import web

from homeassistant.components import frontend
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

HOUSE_DIR = f"{DOMAIN}/house"
CARD_URL = f"/{DOMAIN}/instnt-plan-floor.js"

# Lowercase name, one dot, known extension. No slashes, so no way out of
# the house folder.
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}\.(glb|usdz|json)$")

CONTENT_TYPES = {
    "glb": "model/gltf-binary",
    "usdz": "model/vnd.usdz+zip",
    "json": "application/json",
}


def is_valid_name(name: str) -> bool:
    return _NAME.fullmatch(name) is not None


def house_dir(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(HOUSE_DIR))


class HouseFileView(HomeAssistantView):
    """A file of the house, for a logged-in user or a signed path."""

    url = f"/api/{DOMAIN}/house/{{name}}"
    name = f"api:{DOMAIN}:house"
    requires_auth = True

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        if not is_valid_name(name):
            return web.Response(status=404)
        hass: HomeAssistant = request.app["hass"]
        path = house_dir(hass) / name
        if not await hass.async_add_executor_job(path.is_file):
            return web.Response(status=404)
        return web.FileResponse(
            path,
            headers={
                "Content-Type": CONTENT_TYPES[name.rsplit(".", 1)[1]],
                # The house is private: no shared or proxy caches.
                "Cache-Control": "private, no-store",
            },
        )


async def async_setup_house(hass: HomeAssistant) -> None:
    hass.http.register_view(HouseFileView())
    card = Path(__file__).parent / "frontend" / "instnt-plan-floor.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), cache_headers=False)]
    )
    frontend.add_extra_js_url(hass, CARD_URL)
