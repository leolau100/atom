#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图集版（国风 AI 插画 + 慢运镜）解说渲染器 —— 1920x1080 横屏。

特点：
  * 8-10 张统一画风插画，逐张缓慢 Ken Burns 推拉/平移（亚像素仿射，无抖动）
  * 图间交叉淡入淡出（默认 0.7s），全程无硬切
  * 逐句字幕：白字黑描边、居中偏下，按字数权重对齐配音
  * 关键节点弹窗注释（深色圆角卡 + 金色竖条，淡入上滑）
  * BGM 作底噪（默认 -20dB）+ 少量程序化氛围音效（风/钟/顿点）
  * 音频：配音主轨 + BGM 循环 + SFX，alimiter 防削波

用法：
  /opt/homebrew/bin/python3 render_gallery.py            # 用下方 CONFIG 默认值
  或改 CONFIG 后直接跑；渲染靠 PIL 逐帧 rawvideo 管道喂 ffmpeg。

依赖：Pillow、numpy、ffmpeg（本机精简版无 libass，字幕全部 PIL 绘制）。
"""
import json
import math
import os
import re
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- CONFIG
BASE = "/Users/liulei/Product/WeChatArticle/长篇小说/书籍/凡人修仙传/demo_图集版"
IMG_DIR = "/Users/liulei/Library/Application Support/com.tencent.mac.marvis/MarvisData/User/oAN1i2ZVL5iDaFSnMktQhSsCzaXk/workspace/conv_115ae9bced5f477e8eab44c681544e99"
SCRIPT_MD = f"{BASE}/解说稿_1分钟.md"
AUD = f"{BASE}/配音_1分钟.mp3"
OUT = f"{BASE}/凡人修仙传_图集版demo.mp4"
FONT = "/Applications/VideoFusion-macOS.app/Contents/Resources/Font/SystemFont/zh-hans.ttf"
BGM = "/Users/liulei/Product/WeChatArticle/十分钟读完一本书/assets/bgm/sakartvelo-daydreamer-piano-music-358052.mp3"
TMP = "/tmp/render_gallery"

if not os.path.isdir(TMP):
    os.makedirs(TMP, exist_ok=True)

W, H, FPS = 1920, 1080, 25
LEAD = 1.0          # 片头留白（配音延迟）
TAIL = 1.4          # 片尾余韵
XF = 0.7            # 交叉淡入淡出时长
BGM_VOL = 0.10      # ≈ -20dB
SFX_VOL = 0.05
CRF = 20

TITLE = "凡人修仙传"
SUBTITLE = "1 分钟图集版 · 七玄门"
TAG = "AI 图集解说 · 国风水墨"

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"

# 弹窗注释：(触发句关键词, 小标题, 正文)
POPUPS = [
    ("伪灵根", "测灵根 · 四属性", "杂而不纯，感应灵气最慢"),
    ("毒死", "四年后反杀", "韩立第一次学会自保"),
    ("不出错", "凡人流内核", "赢在不犯错，不在天赋"),
]

# Ken Burns 运镜池：(起始缩放, 结束缩放, 水平漂移, 垂直漂移)  漂移按画面宽高比例
MOVES = [
    (1.00, 1.075, 0.00, 0.00),
    (1.075, 1.00, 0.00, -0.01),
    (1.06, 1.06, -0.022, 0.0),
    (1.06, 1.06, 0.022, -0.012),
    (1.02, 1.09, -0.012, 0.008),
]


# ---------------------------------------------------------------- 工具
def ffprobe_dur(path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    return float(out)


def load_font(size):
    return ImageFont.truetype(FONT, size)


F_SUB = load_font(58)
F_SUB2 = load_font(50)
F_TITLE = load_font(44)
F_TAG = load_font(26)
F_POP_T = load_font(34)
F_POP_B = load_font(40)


# ---------------------------------------------------------------- 文稿 → 字幕
def parse_sentences(md_path):
    """返回 [(段落号, 句子文本)]，按 。！？ 断句，去掉 Markdown 标题行。"""
    raw = open(md_path, encoding="utf-8").read()
    paras = [p.strip() for p in raw.split("\n") if p.strip() and not p.strip().startswith("#")]
    out = []
    for pi, para in enumerate(paras):
        for seg in re.split(r"(?<=[。！？])", para):
            seg = seg.strip().lstrip("，、；")
            if seg:
                out.append((pi, seg))
    return out


def wrap(text, maxlen):
    body = text.rstrip("。！？")
    if len(body) <= maxlen:
        return [body]
    n = math.ceil(len(body) / maxlen)
    per = math.ceil(len(body) / n)
    return [body[i:i + per] for i in range(0, len(body), per)]


def build_timeline(sentences, aud_dur):
    """按字数（+句末停顿权重）把配音时长分配到每句。"""
    weights = []
    for _, s in sentences:
        w = len(re.sub(r"\s", "", s))
        if s[-1] in "。！？":
            w += 2.2
        weights.append(w)
    total = sum(weights)
    t = LEAD
    subs = []
    for (pi, s), w in zip(sentences, weights):
        d = aud_dur * w / total
        subs.append({"start": t, "end": t + d, "text": s, "para": pi})
        t += d
    return subs


# ---------------------------------------------------------------- 背景/运镜
class ShotCache:
    def __init__(self, paths):
        self.paths = paths
        self.cache = {}

    def img(self, i):
        if i not in self.cache:
            im = Image.open(self.paths[i]).convert("RGB")
            # 统一到 16:9 工作尺寸，保证运镜精度
            if abs(im.width / im.height - 16 / 9) > 1e-3:
                tw, th = 2304, 1296
                im = im.resize((tw, th), Image.LANCZOS)
            self.cache[i] = im
        return self.cache[i]


def ken_burns(im, prog, move):
    """按进度返回 1920x1080 帧（亚像素仿射，避免抖动）。"""
    z0, z1, dx, dy = move
    z = z0 + (z1 - z0) * prog
    sw, sh = im.size
    cw, ch = sw / z, sh / z
    cx = sw / 2 + dx * sw * prog
    cy = sh / 2 + dy * sh * prog
    x0 = min(max(cx - cw / 2, 0), sw - cw)
    y0 = min(max(cy - ch / 2, 0), sh - ch)
    return im.transform((W, H), Image.AFFINE,
                        (cw / W, 0, x0, 0, ch / H, y0), resample=Image.BICUBIC)


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    nx = (xx - W / 2) / (W / 2)
    ny = (yy - H / 2) / (H / 2)
    r = np.sqrt(nx ** 2 + ny ** 2) / math.sqrt(2)
    alpha = np.clip((r - 0.55) / 0.55, 0, 1) ** 2 * 120
    a = np.zeros((H, W, 4), dtype=np.uint8)
    a[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(a, "RGBA")


VIGNETTE = make_vignette()


def draw_text_layer(size, items):
    """items: [(text, font, xy, fill, stroke_width, anchor)] → RGBA 图层。"""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for text, font, xy, fill, stroke, anchor in items:
        d.text(xy, text, font=font, fill=fill, anchor=anchor,
               stroke_width=stroke, stroke_fill=(8, 8, 9, 235))
    return layer


# ---------------------------------------------------------------- 静态层
def build_header():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((72, 56), TITLE, font=F_TITLE, fill=(238, 226, 202, 240),
           stroke_width=3, stroke_fill=(0, 0, 0, 200))
    w = d.textlength(TITLE, font=F_TITLE)
    d.text((72 + w + 18, 70), SUBTITLE, font=F_TAG, fill=(206, 190, 160, 215),
           stroke_width=2, stroke_fill=(0, 0, 0, 180))
    d.rectangle([72, 112, 72 + 132, 114], fill=(198, 166, 106, 190))
    layer = layer.filter(ImageFilter.GaussianBlur(0.4))
    return layer


HEADER = build_header()


def build_footer():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((W - 60, H - 48), TAG, font=F_TAG, fill=(196, 196, 190, 170),
           anchor="rs", stroke_width=2, stroke_fill=(0, 0, 0, 150))
    return layer


FOOTER = build_footer()


# ---------------------------------------------------------------- 弹窗注释
def build_popup(title, body):
    pad_x, pad_y = 34, 26
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bt = tmp.textbbox((0, 0), title, font=F_POP_T)
    bb = tmp.textbbox((0, 0), body, font=F_POP_B)
    tw = max(bt[2] - bt[0], bb[2] - bb[0])
    box_w = tw + pad_x * 2 + 18
    box_h = (bt[3] - bt[1]) + (bb[3] - bb[1]) + pad_y * 2 + 20
    card = Image.new("RGBA", (int(box_w), int(box_h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, box_w - 1, box_h - 1], radius=14,
                        fill=(12, 14, 16, 205), outline=(198, 166, 106, 200), width=2)
    d.rectangle([0, 10, 6, box_h - 10], fill=(198, 166, 106, 235))
    d.text((pad_x + 8, pad_y - 4), title, font=F_POP_T, fill=(214, 190, 146, 245))
    d.text((pad_x + 8, pad_y + (bt[3] - bt[1]) + 14), body, font=F_POP_B,
           fill=(250, 248, 244, 250), stroke_width=2, stroke_fill=(0, 0, 0, 120))
    return card


POPUP_LAYERS = [(kw, build_popup(t, b)) for kw, t, b in POPUPS]


def popup_windows(subs):
    """把弹窗锚到命中关键词的句子时间窗。"""
    wins = []
    for kw, card in POPUP_LAYERS:
        for s in subs:
            if kw in s["text"]:
                start = max(s["start"] - 0.25, LEAD + 0.2)
                wins.append((start, start + 3.4, card))
                break
    return wins


def draw_popups(frame, t, wins):
    for start, end, card in wins:
        if not (start <= t <= end):
            continue
        fade_in, fade_out = 0.32, 0.35
        if t < start + fade_in:
            k = (t - start) / fade_in
        elif t > end - fade_out:
            k = max(0.0, (end - t) / fade_out)
        else:
            k = 1.0
        k = max(0.0, min(1.0, k))
        c = card.copy()
        alpha = c.getchannel("A").point(lambda v, k=k: int(v * k))
        c.putalpha(alpha)
        x = 78
        y = int(168 + (1 - k) * 16)
        frame.alpha_composite(c, (x, y))
    return frame


# ---------------------------------------------------------------- 音效（程序化生成）
def _write_wav(path, data, sr=48000):
    data = np.clip(data, -1, 1)
    pcm = (data * 32767).astype(np.int16)
    with wave.open(path, "w") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(pcm.tobytes())


def ensure_sfx():
    """风 / 钟 / 顿点 三个极轻微的氛围音效（避免外部素材版权与缺失）。"""
    sr = 48000
    rng = np.random.default_rng(7)
    paths = {}

    # 风：低通噪声 + 缓慢包络
    dur = 4.2
    n = int(sr * dur)
    noise = rng.normal(0, 1, n)
    kernel = np.ones(600) / 600.0
    noise = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.linspace(0, math.pi, n)) ** 2
    wind = noise / (np.max(np.abs(noise)) + 1e-9) * env * 0.55
    p = f"{TMP}/sfx_wind.wav"
    _write_wav(p, wind, sr)
    paths["wind"] = p

    # 钟：220Hz 基频 + 五度泛音，指数衰减
    dur = 2.6
    n = int(sr * dur)
    t = np.arange(n) / sr
    bell = (np.sin(2 * math.pi * 220 * t) * 0.6
            + np.sin(2 * math.pi * 330 * t) * 0.25
            + np.sin(2 * math.pi * 550 * t) * 0.12)
    env = np.exp(-2.6 * t) * (1 - np.exp(-140 * t))
    p = f"{TMP}/sfx_bell.wav"
    _write_wav(p, bell * env * 0.6, sr)
    paths["bell"] = p

    # 顿点：低频短促
    dur = 0.5
    n = int(sr * dur)
    t = np.arange(n) / sr
    thump = np.sin(2 * math.pi * (70 - 30 * t) * t) * np.exp(-16 * t)
    p = f"{TMP}/sfx_hit.wav"
    _write_wav(p, thump * 0.7, sr)
    paths["hit"] = p
    return paths


# ---------------------------------------------------------------- 序列解析
def collect_images():
    """按 01..09 顺序收集插画；scene05 若存在修正版则优先使用。"""
    fix = f"{IMG_DIR}/药庐授功卷_scene02.png"
    files = []
    for i in range(1, 10):
        cand = f"{IMG_DIR}/fanren_scene{i:02d}.png"
        if i == 5 and os.path.exists(fix):
            cand = fix
        if not os.path.exists(cand):
            raise SystemExit(f"[ERR] 缺图：{cand}")
        files.append(cand)
    return files


def render_video():
    aud_dur = ffprobe_dur(AUD)
    total = LEAD + aud_dur + TAIL
    subs = build_timeline(parse_sentences(SCRIPT_MD), aud_dur)
    wins = popup_windows(subs)

    imgs = collect_images()
    shot = ShotCache(imgs)
    n = len(imgs)
    shot_dur = (total + (n - 1) * XF) / n      # 单镜头时长（含重叠）
    step = shot_dur - XF                       # 相邻镜头起点间隔
    frames = int(round(total * FPS))

    print(f"[*] 配音 {aud_dur:.2f}s → 成片 {total:.2f}s / {frames} 帧 / "
          f"{n} 镜 × {shot_dur:.2f}s / 转场 {XF}s")
    print(f"[*] 字幕 {len(subs)} 句，弹窗 {len(wins)} 处")

    sfx = ensure_sfx()
    sfx_plan = [(sfx["wind"], step * 1, 0.9), (sfx["hit"], wins[0][0], 0.55),
                (sfx["bell"], wins[1][0], 0.5), (sfx["hit"], wins[-1][0], 0.45)]

    out_audio = f"{TMP}/mix.m4a"
    cmd_in = [FFMPEG, "-y", "-v", "error", "-i", AUD,
              "-stream_loop", "-1", "-i", BGM]
    for p, _, _ in sfx_plan:
        cmd_in += ["-i", p]
    fc = [f"[0:a]aresample=48000,adelay={int(LEAD*1000)}|{int(LEAD*1000)},volume=1.0[a0]",
          f"[1:a]aresample=48000,atrim=0:{total:.2f},asetpts=N/SR/TB,volume={BGM_VOL},"
          f"afade=t=out:st={max(total-1.6,0):.2f}:d=1.6[b0]"]
    labels = "[a0][b0]"
    for k, (p, t0, v) in enumerate(sfx_plan, start=2):
        ms = int(t0 * 1000)
        fc.append(f"[{k}:a]aresample=48000,adelay={ms}|{ms},volume={SFX_VOL*v:.3f}[s{k}]")
        labels += f"[s{k}]"
    fc.append(f"{labels}amix=inputs={2+len(sfx_plan)}:duration=longest:normalize=0,"
              f"alimiter=limit=0.95,atrim=0:{total:.2f}[aout]")
    subprocess.run(cmd_in + ["-filter_complex", ";".join(fc), "-map", "[aout]",
                             "-c:a", "aac", "-b:a", "192k", out_audio],
                   check=True)

    cmd = [FFMPEG, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", out_audio,
           "-c:v", "libx264", "-preset", "medium", "-crf", str(CRF),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
           "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    sub_cache = {}
    for f in range(frames):
        t = f / FPS
        i = min(int(t // step), n - 1)
        local = t - i * step
        prog = min(max(local / shot_dur, 0.0), 1.0)
        base = ken_burns(shot.img(i), prog, MOVES[i % len(MOVES)])
        if i < n - 1 and local > step:
            k = min((local - step) / XF, 1.0)
            t2 = t - (i + 1) * step
            base = Image.blend(base,
                               ken_burns(shot.img(i + 1),
                                         min(max(t2 / shot_dur, 0.0), 1.0),
                                         MOVES[(i + 1) % len(MOVES)]), k)
        frame = base.convert("RGBA")
        frame.alpha_composite(VIGNETTE)
        frame.alpha_composite(HEADER)

        for s in subs:
            if s["start"] <= t < s["end"]:
                if s["text"] not in sub_cache:
                    lines = wrap(s["text"], 13)
                    font = F_SUB if len(lines) == 1 else F_SUB2
                    gap = 8 if len(lines) == 1 else 14
                    lh = font.size + gap
                    items = []
                    for li, line in enumerate(lines):
                        y = H - 168 - lh * (len(lines) - 1 - li) + gap / 2
                        items.append((line, font, (W // 2, y), (252, 251, 248, 255), 6, "mm"))
                    sub_cache[s["text"]] = draw_text_layer((W, H), items)
                frame.alpha_composite(sub_cache[s["text"]])
                break

        draw_popups(frame, t, wins)
        frame.alpha_composite(FOOTER)
        proc.stdin.write(frame.convert("RGB").tobytes())
        if f % 250 == 0:
            print(f"    帧 {f}/{frames}", flush=True)

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"[ERR] ffmpeg 渲染失败 code={proc.returncode}")
    print(f"[OK] {OUT}  {ffprobe_dur(OUT):.2f}s  {os.path.getsize(OUT)/1048576:.1f}MB")


if __name__ == "__main__":
    render_video()
