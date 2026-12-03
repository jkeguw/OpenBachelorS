from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from ..util import runtime_assets


router = APIRouter()
CHANNEL = "/sub-server/communication-channel"
API = CHANNEL + "/api"
CACHE_DIR = "communication-channel"
CACHE_PAGE_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "media-src 'self' blob:; base-uri 'none'; form-action 'none'"
)


@router.get(API + "/user-notice")
async def communication_channel_user_notice():
    return {"data": {"redDot": False}}


@router.get("/page/communication-channel", response_class=HTMLResponse)
async def communication_channel_page():
    entry = runtime_assets.generated_path(CACHE_DIR, "index.html")
    if entry.is_file():
        return FileResponse(
            entry,
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-store", "Content-Security-Policy": CACHE_PAGE_POLICY},
        )

    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>罗德岛动态频道</title>
    <style>
        :root { color-scheme: light dark; }
        body { margin: 2rem 1rem; font: 1rem/1.6 system-ui, sans-serif; text-align: center; }
        h1 { font-size: 1.25rem; }
    </style>
</head>
<body>
    <main>
        <h1>罗德岛动态频道</h1>
        <p>暂无动态。</p>
    </main>
    <script>
        if (window.__JSBridge__ && typeof window.__JSBridge__.postMessage === "function") {
            window.__JSBridge__.postMessage(JSON.stringify({type: "ready"}));
        }
    </script>
</body>
</html>"""


@router.get(CHANNEL + "/assets/{name:path}", include_in_schema=False)
@router.head(CHANNEL + "/assets/{name:path}", include_in_schema=False)
async def communication_channel_asset(name: str):
    root = runtime_assets.generated_path(CACHE_DIR, "assets").resolve()
    relative = Path(name)
    if relative.drive or relative.root or ".." in relative.parts or "\0" in name:
        raise HTTPException(status_code=404)
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path)


def channel_response(data):
    return {"code": 0, "msg": "", "data": data}


@router.post(API + "/auth/token")
async def communication_channel_token():
    return channel_response({
        "accessToken": "local",
        "expiresIn": 86400,
        "uid": "local",
        "nickname": "博士",
    })


@router.get(API + "/categories")
async def communication_channel_categories():
    return channel_response({"categories": []})


@router.get(API + "/emojis")
async def communication_channel_emojis():
    return channel_response({"emojis": {}})


@router.get(API + "/posts")
async def communication_channel_posts():
    return channel_response({"posts": [], "nextCursor": None, "hasMore": False})


@router.post(API + "/posts/mark-read")
async def communication_channel_mark_read():
    return channel_response({})


@router.post(API + "/posts/{post_id}/favorite")
@router.delete(API + "/posts/{post_id}/favorite")
async def communication_channel_favorite(post_id: str, request: Request):
    return channel_response({"favorited": request.method == "POST"})
