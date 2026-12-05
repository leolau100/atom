"""mitmproxy 脚本：抓取 SAMI / TTS 相关的 WebSocket 握手与消息帧。

用法:
    ~/.local/bin/mitmdump -s capture_ws.py --listen-port 8888 --set confdir="$HOME/.mitmproxy"

输出 /tmp/jy_wscapture/:
    - ws_events.log   每条 WS 消息的 URL、方向、内容（二进制标记长度）
"""
import json
import os
import time

OUT = "/tmp/jy_wscapture"
os.makedirs(OUT, exist_ok=True)
LOG = os.path.join(OUT, "ws_events.log")
ws_urls = set()


def _w(line):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def request(flow):
    # 记录 WS 握手请求的完整 URL 和全部请求头（含可能的鉴权）
    url = flow.request.pretty_url
    if "sami" in url.lower() or "tts" in url.lower() or "websocket" in str(flow.request.headers).lower():
        key = url
        if key not in ws_urls:
            ws_urls.add(key)
            _w(f"\n{'='*70}")
            _w(f"[WS-HANDSHAKE] {time.strftime('%H:%M:%S')} {url}")
            _w(f"[HEADERS] {json.dumps(dict(flow.request.headers), ensure_ascii=False)}")


def websocket_handshake(flow):
    url = flow.request.pretty_url
    _w(f"\n{'#'*70}")
    _w(f"[WS-OPEN] {time.strftime('%H:%M:%S')} {url}")
    _w(f"[REQ-HEADERS] {json.dumps(dict(flow.request.headers), ensure_ascii=False)}")
    try:
        _w(f"[RESP-HEADERS] {json.dumps(dict(flow.response.headers), ensure_ascii=False)}")
    except Exception:
        pass


def websocket_message(flow):
    url = flow.request.pretty_url
    msg = flow.messages[-1]
    direction = "CLIENT->SERVER" if msg.from_client else "SERVER->CLIENT"
    content = msg.content
    if isinstance(content, bytes):
        try:
            text = content.decode("utf-8")
            is_text = True
        except UnicodeDecodeError:
            text = f"<binary {len(content)} bytes>"
            is_text = False
    else:
        text = str(content)
        is_text = True
    if is_text and len(text) > 4000:
        text = text[:4000] + f"...<truncated, total {len(text)}>"
    _w(f"[{time.strftime('%H:%M:%S.%f')[:-3]}] [{direction}] {url}")
    _w(f"    {text}")
