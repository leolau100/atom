"""mitmproxy 脚本：抓取剪映 TTS 合成相关的所有请求（HTTP + WebSocket），重点看加密/合成接口。

输出 /tmp/jy_wscapture/:
    - full_urls.log      所有剪映请求完整URL+请求体
    - full_responses/    所有响应体
    - ws_frames.log      WebSocket 帧
"""
import json
import os
import time

OUT = "/tmp/jy_wscapture"
RESP = os.path.join(OUT, "full_responses")
os.makedirs(RESP, exist_ok=True)
URLS = os.path.join(OUT, "full_urls.log")
WSLOG = os.path.join(OUT, "ws_frames.log")

JY = ("ulikecam.com", "jianying.com", "bytedance.com", "snssdk.com", "byteimg.com", "bytecdn.com")


def _w(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def request(flow):
    url = flow.request.pretty_url
    host = flow.request.host
    if not any(d in host for d in JY):
        return
    body = ""
    try:
        body = flow.request.get_text()[:3000]
    except Exception:
        pass
    _w(URLS, f"\n[{time.strftime('%H:%M:%S')}] {flow.request.method} {url}")
    if body:
        _w(URLS, f"    BODY: {body}")


def response(flow):
    url = flow.request.pretty_url
    host = flow.request.host
    if not any(d in host for d in JY):
        return
    ct = flow.response.headers.get("content-type", "")
    content = flow.response.content or b""
    if not content:
        return
    # 保存 JSON / 文本 / 音频响应（跳过图片）
    if ("json" in ct or "text" in ct or "octet" in ct or "audio" in ct
            or content[:1] in (b"{", b"[")) and "image" not in ct:
        ts = int(time.time() * 1000)
        path = url.split("?")[0].replace("https://", "").replace("/", "_")[-60:]
        safe = "".join(c if c.isalnum() or c in "_.-" else "_" for c in path)
        fp = os.path.join(RESP, f"{ts}_{safe}")
        with open(fp, "wb") as f:
            f.write(content)


def websocket_handshake(flow):
    _w(WSLOG, f"\n{'='*60}\n[WS-OPEN] {flow.request.pretty_url}")
    _w(WSLOG, f"[HEADERS] {json.dumps(dict(flow.request.headers), ensure_ascii=False)}")


def websocket_message(flow):
    url = flow.request.pretty_url
    msg = flow.messages[-1]
    d = "C->S" if msg.from_client else "S->C"
    c = msg.content
    if isinstance(c, bytes):
        try:
            t = c.decode("utf-8")
        except UnicodeDecodeError:
            t = f"<binary {len(c)}B>"
    else:
        t = str(c)
    if len(t) > 3000:
        t = t[:3000] + "...<trunc>"
    _w(WSLOG, f"[{time.strftime('%H:%M:%S.%f')[:-3]}] [{d}] {url}\n    {t}")
