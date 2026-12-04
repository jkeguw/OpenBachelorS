import logging
import re

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response, StreamingResponse

from ..util.helper import get_httpx_client


logger = logging.getLogger(__name__)
router = APIRouter()
CHANNEL = "/sub-server/communication-channel"
API = CHANNEL + "/api"
ASSETS = CHANNEL + "/assets/"
ENTRY = "/page/communication-channel"
OFFICIAL_WEBVIEW = "https://ak-webview.hypergryph.com"
OFFICIAL_CDN = "https://web.hycdn.cn/"
CDN_ASSET = re.compile(
    r"(?:arknights/webview/[\w-]+/communication_channel/|static/js/umd/react(?:-dom)?/"
    r"|webview/static/fonts/|hg_(?:account_)?web_sdk/lib/)[\w@./-]+",
    re.ASCII,
)
NO_STORE = {"Cache-Control": "no-store"}
PAGE_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "media-src 'self' blob:; base-uri 'none'; form-action 'none'"
)


async def fetch_official_static(method, url, *, range_headers=None, stream=False):
    # The native page URL carries a local token. Build a fresh request to the public URL.
    headers = {"Accept-Encoding": "identity", **(range_headers or {})}
    request = httpx.Request(method, url, headers=headers)
    return await get_httpx_client().send(request, stream=stream, follow_redirects=False)


def rewrite_official_urls(content):
    return content.replace((OFFICIAL_WEBVIEW + CHANNEL).encode(), CHANNEL.encode()).replace(
        OFFICIAL_CDN.encode(), ASSETS.encode(),
    )


class OfficialAssetResponse(StreamingResponse):
    def __init__(self, upstream, headers):
        self.upstream = upstream
        super().__init__(upstream.aiter_raw(), status_code=upstream.status_code, headers=headers)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.upstream.aclose()


@router.get(API + "/user-notice")
async def communication_channel_user_notice():
    return {"data": {"redDot": False}}


@router.get(ENTRY, response_class=HTMLResponse)
async def communication_channel_page():
    try:
        upstream = await fetch_official_static("GET", OFFICIAL_WEBVIEW + ENTRY)
    except httpx.RequestError as exc:
        logger.warning("Communication channel page unavailable: %s", exc)
    else:
        media_type = upstream.headers.get("content-type", "").partition(";")[0].strip().lower()
        if upstream.status_code == 200 and media_type == "text/html":
            return HTMLResponse(
                rewrite_official_urls(upstream.content),
                headers={**NO_STORE, "Content-Security-Policy": PAGE_POLICY},
            )
        logger.warning("Unexpected communication channel page: HTTP %d (%s)", upstream.status_code, media_type)

    return HTMLResponse("""<!DOCTYPE html>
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
</html>""", headers=NO_STORE)


@router.get(ASSETS + "{name:path}", include_in_schema=False)
@router.head(ASSETS + "{name:path}", include_in_schema=False)
async def communication_channel_asset(name: str, request: Request):
    if not CDN_ASSET.fullmatch(name) or {"", ".", ".."}.intersection(name.split("/")):
        return Response(status_code=404, headers=NO_STORE)

    rewrite = name.endswith((".js", ".mjs", ".css"))
    range_headers = {} if rewrite else {
        key: request.headers[key] for key in ("range", "if-range") if key in request.headers
    }
    stream = request.method == "GET" and not rewrite
    try:
        upstream = await fetch_official_static(
            request.method, OFFICIAL_CDN + name, range_headers=range_headers, stream=stream,
        )
    except httpx.RequestError as exc:
        logger.warning("Communication channel asset unavailable (%s): %s", name, exc)
        return Response(status_code=502, headers=NO_STORE)

    headers = NO_STORE.copy()
    if upstream.status_code not in (200, 206):
        await upstream.aclose()
        if upstream.status_code == 416 and "content-range" in upstream.headers:
            headers["Content-Range"] = upstream.headers["content-range"]
        status = upstream.status_code if 400 <= upstream.status_code < 500 else 502
        return Response(status_code=status, headers=headers)

    if "content-type" in upstream.headers:
        headers["Content-Type"] = upstream.headers["content-type"]
    if rewrite:
        if request.method == "HEAD":
            response = Response(headers=headers)
            del response.headers["content-length"]
            return response
        return Response(rewrite_official_urls(upstream.content), headers=headers)

    for key in ("content-length", "content-encoding", "content-range", "accept-ranges", "etag", "last-modified"):
        if key in upstream.headers:
            headers[key] = upstream.headers[key]
    if stream:
        return OfficialAssetResponse(upstream, headers)
    return Response(status_code=upstream.status_code, headers=headers)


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
