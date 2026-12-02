"""The house files are only served to a logged-in user or a signed path."""

from datetime import timedelta

import pytest

from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.instnt_hub.const import DOMAIN
from custom_components.instnt_hub.house import CARD_URL, house_dir, is_valid_name

MODEL = b"glTF-test-bytes"


@pytest.fixture
async def house(hass: HomeAssistant):
    folder = house_dir(hass)
    await hass.async_add_executor_job(lambda: folder.mkdir(parents=True, exist_ok=True))
    await hass.async_add_executor_job((folder / "cube.glb").write_bytes, MODEL)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


@pytest.mark.parametrize("name", ["cube.glb", "ground-floor.usdz", "house.json", "f1.glb"])
def test_valid_names(name):
    assert is_valid_name(name)


@pytest.mark.parametrize("name", [
    "../secrets.yaml", "..", ".glb", "Cube.glb", "cube.GLB", "cube.glb.bak",
    "cube", "a/b.glb", "cube.exe", "-cube.glb", "x" * 65 + ".glb", "cube.glb\n",
])
def test_invalid_names(name):
    assert not is_valid_name(name)


async def test_logged_in_user_gets_the_model(hass, house, hass_client):
    client = await hass_client()
    resp = await client.get(f"/api/{DOMAIN}/house/cube.glb")
    assert resp.status == 200
    assert await resp.read() == MODEL
    assert resp.headers["Content-Type"] == "model/gltf-binary"
    assert "no-store" in resp.headers["Cache-Control"]


async def test_without_login_nothing(hass, house, hass_client_no_auth):
    client = await hass_client_no_auth()
    resp = await client.get(f"/api/{DOMAIN}/house/cube.glb")
    assert resp.status == 401


async def test_signed_path_works_without_login(hass, house, hass_client_no_auth, hass_access_token):
    refresh = hass.auth.async_validate_access_token(hass_access_token)
    signed = async_sign_path(hass, f"/api/{DOMAIN}/house/cube.glb", timedelta(minutes=5), refresh_token_id=refresh.id)
    client = await hass_client_no_auth()
    resp = await client.get(signed)
    assert resp.status == 200
    assert await resp.read() == MODEL


async def test_signed_path_is_for_one_file(hass, house, hass_client_no_auth, hass_access_token):
    refresh = hass.auth.async_validate_access_token(hass_access_token)
    signed = async_sign_path(hass, f"/api/{DOMAIN}/house/cube.glb", timedelta(minutes=5), refresh_token_id=refresh.id)
    client = await hass_client_no_auth()
    resp = await client.get(signed.replace("cube.glb", "house.json"))
    assert resp.status == 401


async def test_expired_signed_path_is_refused(hass, house, hass_client_no_auth, hass_access_token):
    refresh = hass.auth.async_validate_access_token(hass_access_token)
    signed = async_sign_path(hass, f"/api/{DOMAIN}/house/cube.glb", timedelta(seconds=-1), refresh_token_id=refresh.id)
    client = await hass_client_no_auth()
    resp = await client.get(signed)
    assert resp.status == 401


async def test_traversal_and_unknown_files(hass, house, hass_client):
    client = await hass_client()
    for path in ["..%2Fconfiguration.yaml", "%2E%2E%2Fsecrets.yaml", "missing.glb", "cube.txt"]:
        resp = await client.get(f"/api/{DOMAIN}/house/{path}")
        # HA's security filter answers 400 before the view sees a traversal.
        assert resp.status in (400, 404), path


async def test_card_is_served(hass, house, hass_client_no_auth):
    client = await hass_client_no_auth()
    resp = await client.get(CARD_URL)
    assert resp.status == 200
    assert "instnt-plan-floor" in await resp.text()
