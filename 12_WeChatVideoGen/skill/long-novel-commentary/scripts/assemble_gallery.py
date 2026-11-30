# -*- coding: utf-8 -*-
"""拼接分段视频并混音输出成片"""
import json
import os
import subprocess
import sys

WS = "/Users/liulei/Library/Application Support/com.tencent.mac.marvis/MarvisData/User/oAN1i2ZVL5iDaFSnMktQhSsCzaXk/workspace/conv_115ae9bced5f477e8eab44c681544e99"
SEGDIR = f"{WS}/temp/seg"
OUT = "/Users/liulei/Product/WeChatArticle/长篇小说/书籍/凡人修仙传/分节解说/第11-20节/解说视频.mp4"
VOICE = "/Users/liulei/Product/WeChatArticle/长篇小说/书籍/凡人修仙传/分节解说/第11-20节/解说.mp3"
BGM = "/Users/liulei/Product/WeChatArticle/十分钟读完一本书/assets/bgm/sakartvelo-daydreamer-piano-music-358052.mp3"
FF = "/opt/homebrew/bin/ffmpeg"

D = json.load(open(f"{WS}/temp/timeline.json", encoding="utf-8"))
TOTAL = D["total"]
LEAD = D["lead"]
N = len(D["shots"])


def concat(ks, out):
    lst = f"{WS}/temp/seg/list_{len(ks)}.txt"
    with open(lst, "w", encoding="utf-8") as f:
        for k in ks:
            f.write(f"file '{SEGDIR}/{k:03d}.mp4'\n")
    r = subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", lst, "-c", "copy", out], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    return out


def probe(path, key="duration"):
    r = subprocess.run(["/opt/homebrew/bin/ffprobe", "-v", "error", "-show_entries",
                        f"format={key}", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def mux(video, out):
    fc = (
        f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"adelay={int(LEAD*1000)}|{int(LEAD*1000)},"
        f"apad=whole_dur={TOTAL},atrim=0:{TOTAL}[vo];"
        f"[2:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"aloop=loop=-1:size=2000000000,volume=0.10,"
        f"afade=t=in:st=0:d=2.5,atrim=0:{TOTAL},afade=t=out:st={TOTAL-3:.2f}:d=3[bg];"
        f"[vo][bg]amix=inputs=2:duration=first:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,"
        f"aformat=sample_rates=48000:channel_layouts=stereo[a]"
    )
    cmd = [FF, "-y", "-loglevel", "error", "-i", video, "-i", VOICE, "-i", BGM,
           "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-1500:])
    return out


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "preview":
        ks = [0, 1, 2, 3, 4]
        v = concat(ks, f"{WS}/temp/preview_v.mp4")
        print("视频段拼接:", probe(v), "秒")
        o = f"{WS}/temp/preview_final.mp4"
        mux(v, o)
        print("预览成片:", probe(o), "秒 ->", o)
    else:
        ks = list(range(N))
        v = concat(ks, f"{WS}/temp/full_v.mp4")
        print("全片视频:", probe(v), "秒  目标", TOTAL)
        mux(v, OUT)
        print("成片:", probe(OUT), "秒 ->", OUT)
