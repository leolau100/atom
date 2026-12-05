#!/usr/bin/env python3
"""为 tts_speakers_new.csv 中的新增音色（剪映抓包补全）生成随机文案试听音频。

复用 gen_voice_samples.py 的书稿摘句/转码函数，输出到独立目录，避免覆盖旧 164 个。
英文音色（如 en_female_meililuna_moon_bigtts）用英文试听文案。

用法：
    python3 gen_voice_new.py --limit 10
    python3 gen_voice_new.py --limit 0            # 全部 97 个
"""
import argparse
import asyncio
import csv
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_voice_samples as g
from universal_tts import generate_voice_with_meta

CSV_NEW = os.path.join(HERE, "..", "data", "tts_speakers_new.csv")
DEFAULT_OUT = os.path.join(HERE, "..", "data", "音色试听_新增")

EN_TEXT = (
    "Hello, welcome to the voice sample test. Today I will read a short passage "
    "for you. I hope you enjoy this voice and find it pleasant to listen to. "
    "Thank you for taking the time to listen."
)


def load_new():
    with open(CSV_NEW, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [
        {"id": r["speaker_id"], "name": r["name"], "fname": r["filename"],
         "cat": r["category"], "lang": r["lang"]}
        for r in rows
    ]


async def gen_one(sp, outdir, idx, total, text):
    ogg = os.path.join("/tmp", f"jy_new_{idx}.ogg")
    mp3 = os.path.join(outdir, f"{sp['fname']}.mp3")
    han = len(g._HAN.findall(text))
    print(f"[{idx}/{total}] {sp['name']} <{sp['id']}> [{han}字] {text[:22]}…", flush=True)
    try:
        path, backend = await generate_voice_with_meta(
            text, ogg, speaker=sp["id"], backend="sami",
            allow_fallback=False, sami_retries=2,
        )
        if backend != "sami" or not path or not os.path.isfile(path):
            print(f"    x 合成失败: {path}", flush=True)
            return None
        dur = g.duration(path)
        g.to_mp3(path, mp3)
        size = os.path.getsize(mp3) // 1024
        print(f"    OK {mp3} ({dur:.2f}s, {size}KB)", flush=True)
        return {"name": sp["name"], "fname": sp["fname"], "speaker": sp["id"],
                "text": text, "han": han, "dur": dur, "lang": sp["lang"]}
    except Exception as e:
        print(f"    x 异常: {e}", flush=True)
        return None


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10, help="生成数量，0=全部")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--outdir", default=DEFAULT_OUT)
    ap.add_argument("--seed", type=int, default=20261126)
    args = ap.parse_args()

    random.seed(args.seed)
    speakers = load_new()[args.offset:]
    if args.limit > 0:
        speakers = speakers[: args.limit]
    total = len(speakers)
    sentences = g.load_book_sentences()
    print(f"书稿句子池: {len(sentences)} 句", flush=True)
    os.makedirs(args.outdir, exist_ok=True)
    print(f"新增音色 {total} 个 -> {args.outdir}\n", flush=True)

    results = []
    for i, sp in enumerate(speakers, 1):
        text = EN_TEXT if sp["lang"] == "en" else g.build_text(sentences)
        r = await gen_one(sp, args.outdir, i, total, text)
        if r:
            results.append(r)

    log = os.path.join(args.outdir, "文案对照.csv")
    header = ["音色中文名", "文件名", "speaker_id", "语种", "字数", "时长秒", "文案"]
    merged = {}
    if os.path.exists(log):
        with open(log, encoding="utf-8-sig", newline="") as f:
            for row in csv.reader(f):
                if row and len(row) >= 7 and row[0] != header[0]:
                    merged[row[2]] = row
    for r in results:
        merged[r["speaker"]] = [r["name"], r["fname"], r["speaker"], r["lang"],
                                r["han"], f"{r['dur']:.2f}", r["text"]]
    with open(log, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for row in merged.values():
            w.writerow(row)
    print(f"\n完成：本次成功 {len(results)}/{total}，对照累计 {len(merged)} 条 -> {log}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
