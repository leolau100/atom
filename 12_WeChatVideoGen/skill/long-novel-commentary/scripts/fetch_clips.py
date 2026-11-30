#!/usr/bin/env python3
"""从参考视频抽帧：① 生成镜头网格供挑选 ② 按指定时间点导出干净的 1080p 背景帧。

用法：
  python3 fetch_clips.py grid <视频> <起点秒> <终点秒> <步长> <输出网格.png>
  python3 fetch_clips.py pick <视频> <s1,s2,s3...> <输出目录> [裁掉底部像素=78]

导出时裁掉底部烧录字幕条，再居中裁 16:9，缩放到 1920x1080。
"""
import os
import sys

import cv2
import numpy as np

W, H = 1920, 1080


def grid(args):
    src, start, end, step, out = args[1], int(args[2]), int(args[3]), int(args[4]), args[5]
    cap = cv2.VideoCapture(src)
    tiles = []
    for sec in range(start, end, step):
        cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        fr = cv2.resize(fr, (320, 180))
        cv2.putText(fr, f"{sec}s", (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        tiles.append(fr)
    cap.release()
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    canvas = np.zeros((rows * 180, cols * 320, 3), dtype="uint8")
    for i, t in enumerate(tiles):
        canvas[(i // cols) * 180:(i // cols + 1) * 180, (i % cols) * 320:(i % cols + 1) * 320] = t
    cv2.imwrite(out, canvas)
    print("网格保存:", out, canvas.shape, len(tiles), "帧")


def pick(args):
    src, times, out_dir = args[1], args[2], args[3]
    crop_bottom = int(args[4]) if len(args) > 4 else 78
    os.makedirs(out_dir, exist_ok=True)
    cap = cv2.VideoCapture(src)
    picks = [int(x) for x in times.split(",")]
    for sec in picks:
        cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000)
        ok, fr = cap.read()
        if not ok:
            print("跳过得不到的帧:", sec)
            continue
        h, w = fr.shape[:2]
        fr = fr[:h - crop_bottom, :]
        ch, cw = fr.shape[:2]
        tw = int(ch * 16 / 9)
        x0 = (cw - tw) // 2
        fr = cv2.resize(fr[:, x0:x0 + tw], (W, H))
        path = f"{out_dir}/bg_{sec}.png"
        cv2.imwrite(path, fr)
        print("导出:", path)
    cap.release()


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "grid":
        grid(sys.argv)
    elif mode == "pick":
        pick(sys.argv)
    else:
        print(__doc__)
