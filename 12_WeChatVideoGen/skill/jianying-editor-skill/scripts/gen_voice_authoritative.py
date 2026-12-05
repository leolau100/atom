#!/usr/bin/env python3
"""用权威清单(tts_speakers_authoritative.csv)为所有可合成音色生成随机文案试听音频。

- 过滤 VC_ 声音克隆音色（SAMI 无法合成）
- 中文名重复时加 speaker_id 短后缀，避免覆盖
- zh-CN-xxxNeural 走 edge 后端；BV506_streaming 是纯英文音色用英文文案
- 每个音色用不同的随机书稿文案（>=50 字），输出到独立目录

用法：
    python3 gen_voice_authoritative.py --limit 10        # 先跑10个验证
    python3 gen_voice_authoritative.py --limit 0         # 全部
    python3 gen_voice_authoritative.py --limit 0 --offset 50 --resume
"""
import argparse
import asyncio
import csv
import os
import random
import re
import shutil
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_voice_samples as g
from universal_tts import generate_voice_with_meta

CSV_AUTH = os.path.join(HERE, "..", "data", "tts_speakers_authoritative.csv")
DEFAULT_OUT = os.path.join(HERE, "..", "data", "音色试听_权威")

EN_TEXT = (
    "Hello, welcome to the voice sample test. Today I will read a short passage "
    "for you. I hope you enjoy this voice and find it pleasant to listen to. "
    "Thank you for taking the time to listen."
)
EN_SPEAKERS = {"BV506_streaming"}  # 实测只接受英文的纯英文音色


def build_short_text(sentences):
    """挑连续句子拼出约 40-46 字（实测≈10秒）的文案。"""
    for _ in range(300):
        start = random.randrange(len(sentences))
        parts, total = [], 0
        j = start
        while j < len(sentences) and total < 44:
            s = sentences[j]
            n = len(g._HAN.findall(s))
            if total + n > 46 and parts:
                break
            parts.append(s)
            total += n
            j += 1
        if 38 <= total <= 52:
            return "".join(parts)
    # 兜底
    parts, total = [], 0
    while total < 44:
        s = random.choice(sentences)
        parts.append(s)
        total += len(g._HAN.findall(s))
    return "".join(parts)


def load_speakers():
    rows = [r for r in csv.DictReader(open(CSV_AUTH, encoding="utf-8-sig"))
            if not r["speaker_id"].startswith("VC_")]
    # 文件名去重：内部重名加 speaker_id 短标识
    name_cnt = Counter(r["name"].strip() for r in rows)
    sps = []
    seen_fname = set()
    for r in rows:
        name = r["name"].strip()
        sid = r["speaker_id"].strip()
        fname = name
        if name_cnt[name] > 1:
            tag = re.sub(r"^(zh_(male|female)_|ICL_|saturn_|mars_)", "", sid)[:14]
            fname = f"{name}_{tag}"
        # 再兜底去重（极端截断撞名）
        if fname in seen_fname:
            fname = f"{name}_{sid[:20]}"
        seen_fname.add(fname)
        backend = "edge" if sid.startswith("zh-CN-") or "Neural" in sid else "sami"
        lang = "en" if sid in EN_SPEAKERS else "zh"
        sps.append({"id": sid, "name": name, "fname": fname,
                    "backend": backend, "lang": lang, "source": r.get("source", "")})
    return sps


async def gen_one(sp, outdir, idx, total, text):
    ogg = os.path.join("/tmp", f"jy_auth_{idx}.ogg")
    mp3 = os.path.join(outdir, f"{sp['fname']}.mp3")
    han = len(g._HAN.findall(text))
    print(f"[{idx}/{total}] {sp['name']} <{sp['id']}> [{sp['backend']}/{sp['lang']}/{han}字]", flush=True)
    try:
        path, backend = await generate_voice_with_meta(
            text, ogg, speaker=sp["id"], backend=sp["backend"],
            allow_fallback=False, sami_retries=2,
        )
        if not path or not os.path.isfile(path):
            print(f"    x 合成失败: {path}", flush=True)
            return None
        if backend == "edge":
            shutil.copy(path, mp3)  # edge 返回 .ogg.mp3
        else:
            g.to_mp3(path, mp3)
        dur = g.duration(mp3)
        size = os.path.getsize(mp3) // 1024
        print(f"    OK {mp3} ({dur:.2f}s, {size}KB)", flush=True)
        return {"name": sp["name"], "fname": sp["fname"], "speaker": sp["id"],
                "text": text, "han": han, "dur": dur, "lang": sp["lang"],
                "backend": backend}
    except Exception as e:
        print(f"    x 异常: {e}", flush=True)
        return None


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10, help="生成数量，0=全部")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--outdir", default=DEFAULT_OUT)
    ap.add_argument("--seed", type=int, default=20261126)
    ap.add_argument("--resume", action="store_true", help="跳过已有音频的 speaker")
    args = ap.parse_args()

    random.seed(args.seed)
    all_sps = load_speakers()
    sps = all_sps[args.offset:]
    if args.limit > 0:
        sps = sps[: args.limit]
    os.makedirs(args.outdir, exist_ok=True)

    log = os.path.join(args.outdir, "文案对照.csv")
    merged = {}
    header = ["音色中文名", "文件名", "speaker_id", "语种", "后端", "字数", "时长秒", "文案", "来源"]
    if os.path.exists(log):
        with open(log, encoding="utf-8-sig", newline="") as f:
            for row in csv.reader(f):
                if row and len(row) >= 8 and row[0] != header[0]:
                    merged[row[2]] = row

    if args.resume:
        before = len(sps)
        sps = [s for s in sps if s["id"] not in merged]
        print(f"断点续跑：跳过 {before - len(sps)} 个已生成", flush=True)

    total = len(sps)
    sentences = g.load_book_sentences()
    print(f"可合成音色 {len(all_sps)} 个，书稿句子池 {len(sentences)} 句", flush=True)
    print(f"本次生成 {total} 个 -> {args.outdir}\n", flush=True)

    results = []
    for i, sp in enumerate(sps, 1):
        text = EN_TEXT if sp["lang"] == "en" else build_short_text(sentences)
        r = await gen_one(sp, args.outdir, i, total, text)
        if r:
            results.append(r)
            merged[r["speaker"]] = [r["name"], r["fname"], r["speaker"], r["lang"],
                                    r["backend"], r["han"], f"{r['dur']:.2f}", r["text"],
                                    sp["source"]]

    with open(log, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for row in merged.values():
            w.writerow(row)
    print(f"\n完成：本次成功 {len(results)}/{total}，对照累计 {len(merged)} 条 -> {log}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
