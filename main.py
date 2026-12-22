import os
from typing import Any
from fastapi import FastAPI, Query, Response
from fastapi.responses import JSONResponse
import httpx

API_BASE = os.getenv("UPSTREAM_API_BASE", "https://abyss-x-apis.wuaze.com/api")
API_KEY = os.getenv("UPSTREAM_API_KEY", "@dimpiiix")
EXPECTED_KEY = os.getenv("PROXY_API_KEY", "P0K4")

STRIP_KEYS = {"Api_info", "Owner", "powered_by"}

app = FastAPI(title="Telegram Proxy API", version="1.0.0")


def clean_payload(data: Any) -> Any:
    if isinstance(data, dict):
        return {k: clean_payload(v) for k, v in data.items() if k not in STRIP_KEYS}
    if isinstance(data, list):
        return [clean_payload(item) for item in data]
    return data


async def fetch_telegram(nexus: str) -> tuple[dict[str, Any], int]:
    params = {
        "key": API_KEY,
        "type": "telegram",
        "nexus": nexus,
    }
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Origin": "https://abyss-x-apis.wuaze.com",
        "Referer": "https://abyss-x-apis.wuaze.com/",
        "Connection": "keep-alive",
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
        ),
    }

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(30.0, connect=10.0),
            headers=headers,
        ) as client:
            resp = await client.get(API_BASE, params=params)
    except httpx.HTTPError:
        return {"status": False, "error": "Request failed"}, 502

    try:
        data = resp.json()
    except ValueError:
        status_code = resp.status_code if resp.status_code >= 400 else 502
        return {"status": False, "error": "Invalid API response"}, status_code

    if resp.status_code >= 400:
        err_msg = "Upstream error"
        if isinstance(data, dict):
            err_msg = data.get("msg") or data.get("error") or err_msg
        return {"status": False, "error": err_msg}, resp.status_code

    return clean_payload(data), 200


@app.get("/")
@app.get("/api")
async def telegram_proxy(
    key: str | None = Query(default=None),
    id: str | None = Query(default=None),
    username: str | None = Query(default=None),
):
    if key != EXPECTED_KEY:
        return JSONResponse(
            status_code=401,
            content={"status": False, "error": "Unauthorized"},
        )

    clean_id = id.strip() if id else ""
    clean_username = username.strip() if username else ""

    if not clean_id and not clean_username:
        return JSONResponse(
            status_code=400,
            content={"status": False, "error": "Missing id or username parameter"},
        )

    nexus = clean_username if clean_username else clean_id
    payload, status_code = await fetch_telegram(nexus)
    return JSONResponse(status_code=status_code, content=payload)


@app.get("/health")
async def health() -> Response:
    return Response(content="ok", media_type="text/plain")
