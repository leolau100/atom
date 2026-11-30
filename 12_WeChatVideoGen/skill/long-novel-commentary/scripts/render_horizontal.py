#!/usr/bin/env python3
"""横屏 16:9 成片渲染：多背景轮播/镜头池 + 逐句字幕 + 标题栏 + 配音 + BGM。

PIL 逐帧渲染（本机 ffmpeg 精简版无 drawtext/libass），rawvideo 管道喂给 ffmpeg。
字幕按句子字数权重对齐配音时长；背景可静态图轮播，也可动画原片慢切（镜头池）。

用法（配置区改成实际值后）：
  python3 render_horizontal.py
"""
import bisect
import math
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

# ===== 配置区（换片改这里）=====
SCRIPT = "/path/to/解说稿.md"       # 文稿（分段稿时用于重建 chunks 对齐字幕）
AUD = "/path/to/解说.mp3"           # 完整配音
SEGS = []                            # 分段配音 ogg 列表（分段稿时填，按段对齐字幕；整本稿留空）
OUT = "/path/to/解说视频.mp4"
FONT = "/Applications/VideoFusion-macOS.app/Contents/Resources/Font/SystemFont/zh-hans.ttf"
BGM = "/Users/liulei/Product/WeChatArticle/十分钟读完一本书/assets/bgm/sakartvelo-daydreamer-piano-music-358052.mp3"
IMGS = ["/path/to/bg_6.png", "/path/to/bg_15.png"]  # 干净背景帧（fetch_clips.py 导出）
TITLE = "凡人修仙传"
SUBTITLE = "第1-10节 · 七玄门风云"
VOICE_TAG = "活力科普 · 解说"
W, H, FPS = 1920, 1080, 15
LEAD = 1.0                           # 片头留白秒
IMG_SEC = 22.0                       # 每张背景显示秒数（静态轮播）
CHUNK_SIZE = 400                     # 与 tts_long.py 一致
# ================================


def dur_of(p):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
        capture_output=True, text=True,
    )
    return float(r.stdout.strip())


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


def lines_of(chunk, maxlen=26):
    sents = [x.strip() for x in re.split(r"[。！？\n]", chunk) if x.strip()]
    lines = []
    for sent in sents:
        if len(sent) > maxlen:
            buf = ""
            for pp in re.split(r"[，,、]", sent):
                if len(buf + pp) > maxlen and buf:
                    lines.append(buf.rstrip("，"))
                    buf = pp
                else:
                    buf += pp + "，"
            if buf.rstrip("，"):
                lines.append(buf.rstrip("，"))
        else:
            lines.append(sent)
    return [l for l in lines if l]


def build_subs():
    """返回 [(start, end, line), ...]，字幕按字数权重对齐配音时长。"""
    subs = []
    if SEGS:  # 分段配音：每段内按字数分配该段时长
        seg_durs = [dur_of(s) for s in SEGS]
        chunks = split_chunks(open(SCRIPT, encoding="utf-8").read(), CHUNK_SIZE)
        for ci, (chunk, sdur) in enumerate(zip(chunks, seg_durs)):
            lines = lines_of(chunk)
            if not lines:
                continue
            wts = [max(6, len(l)) for l in lines]
            tw = sum(wts)
            seg_start = LEAD + sum(seg_durs[:ci])
            acc = 0.0
            for l, wt in zip(lines, wts):
                span = sdur / tw * wt
                subs.append((seg_start + acc, seg_start + acc + span, l))
                acc += span
        total = sum(seg_durs)
    else:  # 整本配音：按全片字数分配总时长
        total = dur_of(AUD)
        lines = lines_of(open(SCRIPT, encoding="utf-8").read())
        wts = [max(6, len(l)) for l in lines]
        tw = sum(wts)
        acc = 0.0
        for l, wt in zip(lines, wts):
            span = total / tw * wt
            subs.append((LEAD + acc, LEAD + acc + span, l))
            acc += span
    return subs, total


def main():
    subs, total = build_subs()
    dur = total + LEAD + 0.5
    nframe = int(math.ceil(dur * FPS))
    print(f"配音 {total:.1f}s, 成片 {dur:.1f}s, {nframe} 帧, 字幕 {len(subs)} 句", flush=True)

    f_sub = ImageFont.truetype(FONT, 62)
    f_title = ImageFont.truetype(FONT, 74)
    f_tag = ImageFont.truetype(FONT, 34)
    bgs = [Image.open(p).convert("RGB").resize((W, H)) for p in IMGS]
    sub_times = [x[0] for x in subs]

    def cur_sub(t):
        i = bisect.bisect_right(sub_times, t) - 1
        if i < 0:
            return None
        s0, s1, line = subs[i]
        return line if s0 <= t <= s1 else None

    def render_frame(idx):
        t = idx / FPS
        ts = t - LEAD
        si = 0 if ts < 0 else int(ts / IMG_SEC) % len(bgs)
        img = bgs[si].copy()
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 55))  # 轻微暗化让字幕清楚
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, W, 108), fill=(0, 0, 0))     # 顶部标题栏
        d.text((58, 26), TITLE, font=f_title, fill=(245, 220, 150))
        d.text((560, 52), SUBTITLE, font=f_tag, fill=(195, 195, 200))
        line = cur_sub(t)
        if line:
            d.text((W // 2, H - 165), line, font=f_sub, fill=(255, 255, 255),
                   anchor="mm", stroke_width=5, stroke_fill=(8, 8, 8))
        d.text((W - 55, H - 45), VOICE_TAG, font=f_tag, fill=(180, 180, 185),
               anchor="ra", stroke_width=1, stroke_fill=(0, 0, 0))
        return img

    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", AUD]
    if os.path.exists(BGM):
        cmd += ["-stream_loop", "-1", "-i", BGM,
                "-filter_complex",
                "[1:a]aresample=48000,adelay=1000|1000[a1];[2:a]aresample=48000,volume=0.06[a2];"
                "[a1][a2]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-t", str(dur), OUT]

    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for i in range(nframe):
        p.stdin.write(render_frame(i).tobytes())
        if i % 1000 == 0:
            print(f"  帧 {i}/{nframe}", flush=True)
    p.stdin.close()
    err = p.stderr.read().decode("utf-8", "replace")
    p.wait()
    if p.returncode != 0:
        print("ERROR:", err[-2000:])
    else:
        print("完成:", OUT, round(os.path.getsize(OUT) / 1024 / 1024, 1), "MB")


if __name__ == "__main__":
    main()
