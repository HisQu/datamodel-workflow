"""A personal portrait is normalized once and belongs to the authenticated user."""

from __future__ import annotations

import base64
from io import BytesIO

import pytest
from bson import ObjectId
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from datamodel_workflow.runtime import authentication as auth
from datamodel_workflow.http_transport import auth_routes, auth_dependencies
from datamodel_workflow.profile_portrait import (
    PortraitInputError,
    PortraitPolicy,
    normalize_portrait,
)
from datamodel_workflow.routes import profile_portrait
from datamodel_workflow.runtime import profile_portrait as portrait_runtime

pytest_plugins = ("tests.support.mongo",)


def _png(*, size: tuple[int, int] = (24, 24)) -> bytes:
    image = Image.new("RGBA", size, (255, 0, 0, 128))
    output = BytesIO()
    metadata = PngInfo()
    metadata.add_text("Comment", "private metadata")
    image.save(output, format="PNG", pnginfo=metadata)
    return output.getvalue()


def test_portrait_is_a_bounded_metadata_free_jpeg() -> None:
    policy = PortraitPolicy(side_pixels=32)
    result = normalize_portrait(_png(), policy)
    assert b"private metadata" not in result
    with Image.open(BytesIO(result)) as image:
        assert image.format == "JPEG"
        assert image.size == (32, 32)
        assert image.getexif() == {}
        assert image.getpixel((16, 16))[0] > image.getpixel((16, 16))[1]
    gif = BytesIO()
    Image.new("RGB", (2, 2)).save(gif, format="GIF")
    with pytest.raises(PortraitInputError):
        normalize_portrait(gif.getvalue(), policy)
    assert Image.open(BytesIO(gif.getvalue())).format == "GIF"
    assert policy.side_pixels == 32


@pytest.mark.asyncio
@pytest.mark.integration
async def test_portrait_upload_refresh_delete_and_owner_scope(
    disposable_mongo, monkeypatch
) -> None:
    users = disposable_mongo.users
    alice_id, bob_id = ObjectId(), ObjectId()
    for user_id, name in ((alice_id, "alice"), (bob_id, "bob")):
        await users.insert_one(
            {
                "_id": user_id,
                "username": name,
                "email": f"{name}@example.org",
                "email_verified": True,
                "permission_level": 1,
            }
        )

    async def collection(_db: str, _name: str):
        return users

    monkeypatch.setattr(auth, "get_collection", collection)
    monkeypatch.setattr(portrait_runtime, "get_collection", collection)
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/auth")
    app.include_router(
        profile_portrait.create_profile_portrait_router(
            PortraitPolicy(
                max_upload_bytes=10_000,
                max_source_pixels=1_000,
                side_pixels=32,
            )
        )
    )

    @app.get("/identity-probe")
    async def identity_probe(user=Depends(auth_dependencies.get_current_user)):
        return {"portrait_loaded": "portrait_data" in user}

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        alice = {"Authorization": f"Bearer {auth.make_access_token(str(alice_id))}"}
        bob = {"Authorization": f"Bearer {auth.make_access_token(str(bob_id))}"}
        initial = await client.get("/auth/me", headers=alice)
        assert initial.status_code == 200
        assert initial.json()["portrait_data_url"] is None

        uploaded = await client.put(
            "/auth/me/portrait",
            headers=alice,
            files={"file": ("portrait.png", _png(), "image/png")},
        )
        assert uploaded.status_code == 200
        data_url = uploaded.json()["portrait_data_url"]
        assert data_url.startswith("data:image/jpeg;base64,")
        assert (
            base64.b64decode(data_url.partition(",")[2])
            == (await users.find_one({"_id": alice_id}))["portrait_data"]
        )
        assert (await client.get("/auth/me", headers=alice)).json()[
            "portrait_data_url"
        ] == data_url
        assert (await client.get("/auth/me", headers=bob)).json()[
            "portrait_data_url"
        ] is None
        assert (await client.get("/identity-probe", headers=alice)).json() == {
            "portrait_loaded": False,
        }

        removed = await client.delete("/auth/me/portrait", headers=alice)
        assert removed.status_code == 200
        assert removed.json()["portrait_data_url"] is None
        assert "portrait_data" not in await users.find_one({"_id": alice_id})


@pytest.mark.asyncio
@pytest.mark.integration
async def test_rejected_portrait_preserves_previous_image(
    disposable_mongo, monkeypatch
) -> None:
    users = disposable_mongo.users
    user_id = ObjectId()
    await users.insert_one(
        {
            "_id": user_id,
            "username": "alice",
            "email": "alice@example.org",
            "email_verified": True,
            "portrait_data": b"previous",
        }
    )

    async def collection(_db: str, _name: str):
        return users

    monkeypatch.setattr(auth, "get_collection", collection)
    monkeypatch.setattr(portrait_runtime, "get_collection", collection)
    app = FastAPI()
    app.include_router(
        profile_portrait.create_profile_portrait_router(
            PortraitPolicy(
                max_upload_bytes=1_000,
                max_source_pixels=100,
            )
        )
    )
    headers = {"Authorization": f"Bearer {auth.make_access_token(str(user_id))}"}
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        too_many_pixels = await client.put(
            "/auth/me/portrait",
            headers=headers,
            files={"file": ("portrait.png", _png(), "image/png")},
        )
        assert too_many_pixels.status_code == 413
        invalid = await client.put(
            "/auth/me/portrait",
            headers=headers,
            files={"file": ("portrait.svg", b"<svg></svg>", "image/svg+xml")},
        )
        assert invalid.status_code == 400
        too_many_bytes = await client.put(
            "/auth/me/portrait",
            headers=headers,
            files={"file": ("large.png", b"x" * 1_001, "image/png")},
        )
        assert too_many_bytes.status_code == 413
    assert (await users.find_one({"_id": user_id}))["portrait_data"] == b"previous"


@pytest.mark.asyncio
async def test_portrait_processor_fault_is_safe_and_does_not_write(
    monkeypatch, caplog
) -> None:
    def broken(_raw, _policy):
        raise ValueError("private processor details")

    async def forbidden(*_args):
        pytest.fail("Portrait fault must not reach storage")

    monkeypatch.setattr(portrait_runtime, "normalize_portrait", broken)
    monkeypatch.setattr(portrait_runtime, "get_collection", forbidden)
    app = FastAPI()
    app.dependency_overrides[auth_dependencies.get_current_user] = lambda: {
        "_id": "reader"
    }
    app.include_router(
        profile_portrait.create_profile_portrait_router(PortraitPolicy())
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/auth/me/portrait", files={"file": ("p.png", b"test", "image/png")}
        )
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert "private processor details" not in response.text + caplog.text
