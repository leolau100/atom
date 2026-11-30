# -*- coding: utf-8 -*-
"""构建第11-20节图集版时间轴：句级时间 + 镜头分配 + 弹窗窗口。"""
import json
import os
import re

WS = "/Users/liulei/Library/Application Support/com.tencent.mac.marvis/MarvisData/User/oAN1i2ZVL5iDaFSnMktQhSsCzaXk/workspace/conv_115ae9bced5f477e8eab44c681544e99"
TTS_JSON = f"{WS}/temp/tts/segments.json"
IMG_DIR = f"{WS}/temp/img"
OUT = f"{WS}/temp/timeline.json"

LEAD = 1.0
TAIL = 1.4
XF = 0.7
ATEMPO = 0.92            # 配音放慢倍数（atempo=0.92 → 时长 /0.92）
SPEED_DIV = ATEMPO       # 原始时长 / 0.92 = 播放时长

# 图编号 → 文件名
IMG_MAP = {
    10: "10_落叶堆硌脚_浅绿小瓶", 11: "11_掌中翠瓶_叶片纹", 12: "12_张铁拧瓶_脸憋红",
    13: "13_小锤敲瓶_青砖上", 14: "14_瓶身无损_光洁", 15: "15_皮袋藏瓶_贴胸",
    16: "16_夜半光丝入瓶", 17: "17_少年惊退_甩瓶", 18: "18_空地光团汇聚",
    19: "19_瓶身金纹_古字浮现", 20: "20_轻拧即开_不敢信", 21: "21_一滴绿液在瓶口",
    22: "22_墨大夫递银_少年眼亮", 23: "23_四年后少年出谷", 24: "24_老者诡异眼神",
    25: "25_空药架见底", 26: "26_墨大夫背篓下山", 27: "27_空谷独坐",
    28: "28_张铁书信人去", 29: "29_彩霞山小径", 30: "30_巡山弟子盘问",
    31: "31_山崖百人围观", 32: "32_树上观斗", 33: "33_小算盘比划",
    34: "34_红颜祸水剪影", 35: "35_两拨对峙富贫", 36: "36_王大胖一拳取胜",
    37: "37_刀剑相接寒光", 38: "38_腰牌示人供奉", 39: "39_厉师兄登场持刀",
    40: "40_全场呼喊沸腾", 41: "41_风雷刀法刀影", 42: "42_厉虎江湖名号",
    43: "43_软剑赵子灵对峙", 44: "44_厉师兄大喝刀影网", 45: "45_软剑飞天败北",
    46: "46_厉师兄抱拳入松林", 47: "47_溪边银针救人", 48: "48_翻见真容厉师兄",
    49: "49_白玉瓶粉红药丸", 50: "50_抽髓丸揭破质问", 51: "51_厉师兄绝望闭眼",
    52: "52_抉择药丸与银针", 53: "53_结尾独行背影",
}

# 镜头表：(图编号, 起始句索引, 结束句索引-开区间)
SHOTS = [
    (53, 0, 7), (10, 7, 14), (11, 14, 22), (12, 22, 41), (13, 41, 58),
    (14, 58, 70), (15, 70, 79), (16, 79, 93), (17, 93, 99), (18, 99, 116),
    (16, 116, 126), (19, 126, 137), (20, 137, 148), (21, 148, 156),
    (22, 156, 165), (23, 165, 174), (24, 174, 185), (25, 185, 199),
    (26, 199, 205), (27, 205, 210), (28, 210, 218), (29, 218, 224),
    (31, 224, 233), (32, 233, 240), (33, 240, 249), (34, 249, 259),
    (35, 259, 275), (36, 275, 285), (37, 285, 291), (38, 291, 301),
    (41, 301, 311), (39, 311, 316), (40, 316, 322), (41, 322, 338),
    (42, 338, 352), (43, 352, 358), (44, 358, 364), (31, 364, 372),
    (38, 372, 381), (33, 381, 390), (45, 390, 398), (46, 398, 413),
    (33, 413, 427), (47, 427, 442), (48, 442, 450), (49, 450, 471),
    (50, 471, 484), (51, 484, 500), (50, 500, 512), (52, 512, 528),
    (53, 528, 542),
]

# 弹窗：(触发句索引, 小标题, 正文)
POPUPS = [
    (17, "叶纹小瓶 · 拾于落叶堆", "通体浅绿，来路不明，砸不碎"),
    (26, "拧不开的瓶", "通体像一整块铸出来，没有机关"),
    (87, "子时异象", "光丝自天窗垂落，聚成米粒光点"),
    (126, "第八天 · 瓶身现字", "墨绿花纹亮起，浮出金色古字"),
    (166, "四年 · 他十四岁", "口诀练到第三层，银子月月翻倍"),
    (348, "外号 · 厉虎", "记名弟子，把自己打成传奇"),
    (472, "抽髓丸", "二十三种罕见之物，透支寿命"),
    (495, "他也吃过一颗", "一颗分十份，分十次做药引"),
]


def build():
    d = json.load(open(TTS_JSON, encoding="utf-8"))
    segs = d["segments"]

    # 1. 句级时间（段边界用真实时长，段内按字数权重）
    sents = []          # {"text","start","end","dur"}
    t = LEAD
    for sg in segs:
        lines = sg["lines"]
        dur = sg["dur"] / SPEED_DIV
        ws = []
        for ln in lines:
            w = len(re.sub(r"\s", "", ln))
            if ln and ln[-1] in "。！？":
                w += 2.2
            ws.append(w)
        tot = sum(ws)
        for ln, w in zip(lines, ws):
            dd = dur * w / tot
            sents.append({"text": ln, "start": t, "end": t + dd, "dur": dd})
            t += dd
    aud_dur = t - LEAD

    # 2. 镜头时长
    shots = []
    for k, (img, a, b) in enumerate(SHOTS):
        st = sents[a]["start"]
        ed = sents[b - 1]["end"]
        shots.append({"k": k, "img": img, "s0": a, "s1": b,
                      "t0": st, "content": ed - st})

    total = LEAD + aud_dur + TAIL

    # 校验覆盖
    cover = []
    for s in shots:
        cover.append((s["s0"], s["s1"]))
    prev = 0
    for a, b in cover:
        assert a == prev, f"区间不连续 {a} != {prev}"
        prev = b
    assert prev == len(sents), f"未覆盖全部句子 {prev} != {len(sents)}"

    # 3. 弹窗窗口
    pops = []
    for idx, title, body in POPUPS:
        s = sents[idx]
        pops.append({"t": max(s["start"] - 0.15, LEAD + 0.2), "dur": 3.6,
                     "title": title, "body": body, "at": s["text"]})

    out = {"lead": LEAD, "tail": TAIL, "xf": XF, "total": total,
           "aud_dur": aud_dur, "fps": 25, "w": 1920, "h": 1080,
           "sentences": sents, "shots": shots, "popups": pops,
           "img_dir": IMG_DIR,
           "imgs": {str(k): f"{IMG_DIR}/{v}.jpg" for k, v in IMG_MAP.items()}}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)

    print(f"句数 {len(sents)}  镜头 {len(shots)}  配音 {aud_dur:.1f}s  总长 {total:.1f}s "
          f"({total/60:.2f}min)  弹窗 {len(pops)}")
    durs = [s["content"] for s in shots]
    print(f"镜头时长 min {min(durs):.1f}s max {max(durs):.1f}s avg {sum(durs)/len(durs):.1f}s")
    for s in shots:
        flag = "  <== 长" if s["content"] > 44 else ("  <== 短" if s["content"] < 12 else "")
        print(f"  {s['k']+1:02d} 图{s['img']:>2} 句{s['s0']:>3}-{s['s1']-1:>3} "
              f"{s['content']:5.1f}s{flag}")
    print("图片缺失:", [k for k, v in IMG_MAP.items()
                    if not os.path.exists(f"{IMG_DIR}/{v}.jpg")])


if __name__ == "__main__":
    build()
