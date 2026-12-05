"""mitmproxy 脚本：抓取剪映所有请求，重点保存 lv-api/ulikecam 的响应。

用法:
    ~/.local/bin/mitmdump -s capture_voice_api.py --listen-port 8888

抓取结果写入 /tmp/jy_capture/：
    - all_urls.log        所有请求完整 URL（去重）
    - responses/          所有 JSON 响应体
"""
import json
import os
import time

OUT = "/tmp/jy_capture"
RESP = os.path.join(OUT, "responses")
os.makedirs(RESP, exist_ok=True)
URLS = os.path.join(OUT, "all_urls.log")

# 只关心剪映系域名
JY_DOMAINS = ("ulikecam.com", "jianying.com", "bytedance.com", "snssdk.com", "byteeffecttos.com")


def response(flow):
    url = flow.request.pretty_url
    host = flow.request.host
    if not any(d in host for d in JY_DOMAINS):
        return
    # 记录完整 URL
    with open(URLS, "a", encoding="utf-8") as f:
        f.write(f"{flow.request.method} {url}\n")

    ct = flow.response.headers.get("content-type", "")
    content = flow.response.content or b""
    if not content:
        return
    # 保存 JSON / 大响应
    if "json" in ct or content[:1] in (b"{", b"["):
        ts = int(time.time() * 1000)
        path = url.split("?")[0].replace("https://", "").replace("/", "_")[-70:]
        fp = os.path.join(RESP, f"{ts}_{path}.json")
        with open(fp, "wb") as f:
            f.write(content)
