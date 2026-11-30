# -*- coding: utf-8 -*-
"""凡人修仙传 第11-20节 图集版渲染器（分段并行版）

优化点：
1. Ken Burns 用 Image.resize(box=) 一次完成裁剪+缩放（替代 transform 全图重采样）
2. 暗角用 numpy uint16 乘法，一次性预计算乘数图
3. 字幕/页眉/页脚/弹窗均裁剪为条带后 paste，避免全帧 alpha 合成
4. 51 个镜头分段独立编码，多进程并行，最后 concat -c copy
"""
import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WS = "/Users/liulei/Library/Application Support/com.tencent.mac.marvis/MarvisData/User/oAN1i2ZVL5iDaFSnMktQhSsCzaXk/workspace/conv_115ae9bced5f477e8eab44c681544e99"
TL = f"{WS}/temp/timeline.json"
SEGDIR = f"{WS}/temp/seg"
FONT = "/Applications/VideoFusion-macOS.app/Contents/Resources/Font/SystemFont/zh-hans.ttf"
FF = "/opt/homebrew/bin/ffmpeg"

W, H, FPS = 1920, 1080, 25
SUB_SIZE = 56
SUB_STROKE = 5
SUB_BOTTOM = 902
HEAD_TXT = "凡人修仙传 · 第11—20节"
FOOT_TXT = "图集解说"

D = json.load(open(TL, encoding="utf-8"))
SENTS = D["sentences"]
SHOTS = D["shots"]
POPS = D["popups"]
TOTAL = D["total"]
XF = D["xf"]
N = len(SHOTS)

# 每镜渲染区间 [S[k], E[k])
SB = []
EB = []
for k in range(N):
    SB.append(0.0 if k == 0 else SHOTS[k]["t0"])
    EB.append(TOTAL if k == N - 1 else SHOTS[k + 1]["t0"])


# ---------------- 静态层 ----------------
def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx / W - 0.5) * 2.0
    ny = (yy / H - 0.5) * 2.0
    r = np.sqrt(nx * nx * 0.80 + ny * ny)
    m = 1.0 - 0.22 * np.clip((r - 0.50) / 0.80, 0, 1) ** 1.5
    return (np.clip(m, 0.70, 1.0) * 256.0).astype(np.uint16)[:, :, None]


VIG = make_vignette()


def text_layer(txt, size, color, stroke=0, sfill=(0, 0, 0, 255)):
    f = ImageFont.truetype(FONT, size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    box = tmp.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    w = box[2] - box[0] + 4
    h = box[3] - box[1] + 4
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((2 - box[0], 2 - box[1]), txt, font=f, fill=color,
           stroke_width=stroke, stroke_fill=sfill)
    return img


def wrap_sub(text, maxw=1560):
    f = ImageFont.truetype(FONT, SUB_SIZE)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines, cur = [], ""
    for ch in text:
        t = cur + ch
        if d.textlength(t, font=f) > maxw and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = t
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = [lines[0], "".join(lines[1:])]
    return lines


_sub_cache = {}


def sub_layer(text):
    if text in _sub_cache:
        return _sub_cache[text]
    f = ImageFont.truetype(FONT, SUB_SIZE)
    lines = wrap_sub(text)
    lh = 80
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    widths = [d0.textlength(l, font=f) for l in lines]
    w = int(max(widths)) + 2 * SUB_STROKE + 8
    h = lh * len(lines) + 10
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        lw = d0.textlength(l, font=f)
        x = (w - lw) / 2
        d.text((x, i * lh + 2), l, font=f, fill=(255, 255, 255, 252),
               stroke_width=SUB_STROKE, stroke_fill=(0, 0, 0, 255))
    _sub_cache[text] = img
    return img


_head = None


def head_layer():
    global _head
    if _head is None:
        _head = text_layer(HEAD_TXT, 34, (238, 232, 218, 190), stroke=3,
                           sfill=(0, 0, 0, 120))
    return _head


_foot = None


def foot_layer():
    global _foot
    if _foot is None:
        _foot = text_layer(FOOT_TXT, 26, (232, 226, 210, 120), stroke=2,
                           sfill=(0, 0, 0, 90))
    return _foot


_pop_cache = {}


def pop_layer(idx):
    if idx in _pop_cache:
        return _pop_cache[idx]
    p = POPS[idx]
    f1 = ImageFont.truetype(FONT, 46)
    f2 = ImageFont.truetype(FONT, 30)
    pad = 34
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w1 = d0.textlength(p["title"], font=f1)
    w2 = d0.textlength(p["body"], font=f2)
    cw = int(max(w1, w2)) + pad * 2 + 14
    ch = 34 + 62 + 40 + 26
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=14,
                        fill=(16, 14, 12, 208), outline=(198, 168, 108, 210),
                        width=2)
    d.rectangle([pad, 26, pad + 4, ch - 30], fill=(198, 168, 108, 235))
    d.text((pad + 18, 22), p["title"], font=f1, fill=(232, 200, 128, 255))
    d.text((pad + 18, 22 + 60), p["body"], font=f2, fill=(238, 236, 230, 240))
    _pop_cache[idx] = card
    return card


# ---------------- Ken Burns ----------------
def crop_box(prog, mode):
    if mode in (0, 2, 3, 8):
        z = 1.0 + 0.085 * prog
    elif mode in (1, 7):
        z = 1.0 + 0.085 * (1.0 - prog)
    else:
        z = 1.062
    px = py = 0.5
    if mode == 2:
        px = py = 0.28 + 0.44 * prog
    elif mode == 3:
        px = py = 0.72 - 0.44 * prog
    elif mode == 4:
        px = 0.24 + 0.52 * prog
    elif mode == 5:
        px = 0.76 - 0.52 * prog
    elif mode == 6:
        py = 0.24 + 0.52 * prog
    elif mode == 7:
        py = 0.76 - 0.52 * prog
    elif mode == 8:
        px = 0.34 + 0.32 * prog
        py = 0.66 - 0.32 * prog
    return (px, py, z)


_MODE_POOL = [0, 4, 1, 5, 2, 6, 3, 7, 0, 8, 5, 1, 4, 0, 6, 2]


def frame_base(img, sw, sh, prog, mode):
    px, py, z = crop_box(prog, mode)
    cw = sw / z
    chh = sh / z
    x0 = (sw - cw) * px
    y0 = (sh - chh) * py
    fr = img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + chh))
    a = np.asarray(fr, dtype=np.uint16)
    a *= VIG
    a >>= 8
    return Image.fromarray(a.astype(np.uint8))


def sent_at(t):
    lo, hi = 0, len(SENTS) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if SENTS[mid]["start"] <= t:
            lo = mid
        else:
            hi = mid - 1
    s = SENTS[lo]
    if t > s["end"]:
        for j in range(lo + 1, min(lo + 3, len(SENTS))):
            if SENTS[j]["start"] <= t <= SENTS[j]["end"]:
                return SENTS[j]["text"]
    return s["text"]


def pop_at(t):
    for i, p in enumerate(POPS):
        if p["t"] <= t < p["t"] + p["dur"]:
            loc = t - p["t"]
            if loc < 0.30:
                return i, loc / 0.30
            if loc > p["dur"] - 0.32:
                return i, max(0.0, (p["dur"] - loc) / 0.32)
            return i, 1.0
    return None, 0.0


def render_seg(k):
    img_path = D["imgs"][str(SHOTS[k]["img"])]
    img = Image.open(img_path).convert("RGB")
    sw, sh = img.size
    mode = _MODE_POOL[k % len(_MODE_POOL)]
    nxt = None
    if k + 1 < N:
        nxt = Image.open(D["imgs"][str(SHOTS[k + 1]["img"])]).convert("RGB")
        nsw, nsh = nxt.size
        nmode = _MODE_POOL[(k + 1) % len(_MODE_POOL)]

    f0 = int(round(SB[k] * FPS))
    f1 = int(round(EB[k] * FPS))
    dur = EB[k] - SB[k]
    os.makedirs(SEGDIR, exist_ok=True)
    out = f"{SEGDIR}/{k:03d}.mp4"
    cmd = [FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
           "-c:v", "libx264", "-preset", "medium", "-crf", "23",
           "-tune", "stillimage", "-pix_fmt", "yuv420p",
           "-g", "250", "-keyint_min", "25", "-sc_threshold", "0", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                         stderr=subprocess.PIPE)
    head = head_layer()
    foot = foot_layer()
    for f in range(f0, f1):
        t = f / FPS
        prog = min(1.0, max(0.0, (t - SB[k]) / dur))
        fr = frame_base(img, sw, sh, prog, mode)

        # 转场：段尾 XF 与下一镜交叉淡化
        rem = EB[k] - t
        if nxt is not None and rem < XF:
            w = 1.0 - rem / XF
            w = w * w * (3 - 2 * w)
            nprog = min(1.0, max(0.0, (t - SB[k + 1]) / (EB[k + 1] - SB[k + 1])))
            fr2 = frame_base(nxt, nsw, nsh, nprog, nmode)
            fr = Image.blend(fr, fr2, w)

        # 页眉
        fr.paste(head, (76, 48), head)
        # 字幕
        txt = sent_at(t)
        sl = sub_layer(txt)
        fr.paste(sl, ((W - sl.width) // 2, SUB_BOTTOM - sl.height), sl)
        # 弹窗
        pi, fac = pop_at(t)
        if pi is not None:
            card = pop_layer(pi)
            if fac >= 0.999:
                fr.paste(card, ((W - card.width) // 2, 158), card)
            else:
                arr = np.array(card)
                arr[:, :, 3] = (arr[:, :, 3].astype(np.uint16) * fac).astype(np.uint8)
                c2 = Image.fromarray(arr)
                fr.paste(c2, ((W - c2.width) // 2, 158), c2)
        # 页脚
        fr.paste(foot, (W - 70 - foot.width, 1014), foot)

        p.stdin.write(fr.tobytes())
    p.stdin.close()
    err = p.stderr.read().decode("utf-8", "ignore")
    p.wait()
    if p.returncode != 0:
        raise RuntimeError(f"seg {k} ffmpeg 失败: {err[-500:]}")
    return out, f1 - f0


def _work(k):
    t0 = time.time()
    out, nf = render_seg(k)
    return k, time.time() - t0, nf


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "one":
        ks = [int(sys.argv[2])]
    elif mode == "preview":
        ks = [0, 1, 2, 3, 4]
    else:
        ks = list(range(N))
    os.makedirs(SEGDIR, exist_ok=True)
    t0 = time.time()
    if len(ks) == 1 or mode == "one":
        for k in ks:
            r = _work(k)
            print(f"seg {r[0]:02d} {r[1]:.1f}s {r[2]}帧", flush=True)
    else:
        from multiprocessing import Pool
        with Pool(8) as pool:
            for k, el, nf in pool.imap_unordered(_work, ks):
                print(f"seg {k:02d} {el:.1f}s {nf}帧", flush=True)
    print(f"渲染完成 用时 {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
