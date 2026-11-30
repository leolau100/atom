#!/usr/bin/env python3
"""分段 TTS + 拼接：把长稿按约 N 字切块，逐块走剪映 SAMI，再拼成一个 mp3。

用法（先 cd 到 jianying-editor-skill/scripts 并设 JY_SKILL_SCRIPTS）：
  cd ~/.workbuddy/skills/jianying-editor-skill/scripts
  JY_SKILL_SCRIPTS="$PWD" python3 /path/to/tts_long.py <稿件.md> <输出.mp3> <speaker> [chunk_size=400]

示例：
  JY_SKILL_SCRIPTS="$PWD" python3 tts_long.py 解说稿.md 解说.mp3 \
    saturn_zh_male_huolizhengtai2 400
"""
import asyncio
import os
import re
import subprocess
import sys

sys.path.insert(0, os.environ.get("JY_SKILL_SCRIPTS", os.getcwd()))
from universal_tts import generate_voice_with_meta  # noqa: E402

OUT_DIR = "/tmp/long_novel_tts"


def split_chunks(text, size):
    paras = [x for x in text.split("\n") if x.strip()]
    chunks, buf = [], ""
    for para in paras:
        if len(buf) + len(para) > size and buf:
            chunks.append(buf)
            buf = para
        else:
            buf += para + "\n"
    if buf:
        chunks.append(buf)
    return chunks


async def main():
    md, out_mp3, speaker = sys.argv[1], sys.argv[2], sys.argv[3]
    size = int(sys.argv[4]) if len(sys.argv) > 4 else 400
    os.makedirs(OUT_DIR, exist_ok=True)
    text = open(md, encoding="utf-8").read()
    chunks = split_chunks(text, size)
    print("切块数:", len(chunks), "各块字数:", [len(re.sub(r"\s", "", c)) for c in chunks])

    segs = []
    for i, chunk in enumerate(chunks, 1):
        ogg = f"{OUT_DIR}/seg{i:02d}.ogg"
        if not (os.path.exists(ogg) and os.path.getsize(ogg) > 10000):  # 断点续跑
            path, used = await generate_voice_with_meta(
                chunk, ogg, speaker, backend="sami", allow_fallback=False
            )
            if not path:
                raise RuntimeError(f"块{i} TTS 失败：{speaker}")
            print(f"块{i}: {round(os.path.getsize(ogg)/1024)}KB {used}", flush=True)
        segs.append(ogg)

    concat = f"{OUT_DIR}/concat.txt"
    with open(concat, "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", concat, "-c:a", "libmp3lame", "-q:a", "4", out_mp3],
        check=True,
    )
    d = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", out_mp3], capture_output=True, text=True
    ).stdout.strip()
    print("完成:", out_mp3, f"{float(d)/60:.1f} 分钟")


if __name__ == "__main__":
    asyncio.run(main())
