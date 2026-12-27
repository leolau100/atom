#!/usr/bin/env python3
"""06 仓库标准渲染脚本 → 生成 wf.html（供 publish.py 发布）。

用法：
    python3 render_article.py --md /abs/path/to/article.md --theme deepsea
    python3 render_article.py --md _tmp_xxx.md                # md 已在 06 根目录

约定（footer v2，2026-09-08 起）：
  * footer 默认 = footer.html，只含「关于作者 + 加作者好友二维码」。
  * 不再合并 footer-custom.html（已弃用，原「往期推荐 + 支持一下」）
    —— 上一篇/下一篇 改由微信【合集+文末连续阅读】提供，关注卡片为微信原生。
  * 主题 id 从 src/components/ThemeSelector.vue 的 id↔中文名 映射查
    （如 deepsea=静海蓝调、ocean=海洋）。
"""
import os
import re
import sys
import time
import random
import base64
import io
import pathlib
import argparse
import subprocess
from bs4 import BeautifulSoup
from PIL import Image

NA = "/Users/liulei/Product/06_NiceWeChatFile"

# 文末「声明类」小节标题：其正文 + 随后的链接统一缩成 15px / #888888 灰字
DECL_HEADINGS = {"开源协议与合规边界", "版权与侵权声明"}
DECL_FONT = "15px"
DECL_COLOR = "#888888"


def _restyle_decl(el):
    """把元素自身及所有后代的 font-size/color 改写为声明灰字。

    元素原本无 inline style 时（如版权声明正文 p 由主题渲染未加内联样式），
    也补上 15px / #888888，否则会被上面的 `if not style: return` 直接跳过。
    """
    s = el.get("style") or ""
    s = re.sub(r"font-size:\s*\d+px", f"font-size:{DECL_FONT}", s)
    if "font-size:" not in s:
        s = (s + f"; font-size:{DECL_FONT}").strip("; ")
    s = re.sub(r"color:\s*(rgb\([^)]*\)|#[0-9a-fA-F]{3,8})", f"color:{DECL_COLOR}", s)
    if "color:" not in s:
        s = (s + f"; color:{DECL_COLOR}").strip("; ")
    el["style"] = s


def unwrap_link_spans(html):
    """解开 <a> 内由中英混排渲染产生的 <span>，只保留纯文字。

    微信公众号编辑器会把 <a> 内带独立样式的 <span>（如英文单词被单独包一层
    color:#222222）识别成特殊内容，在文字前插入 📄 文档小图标（2026-12-05 踩坑）。
    解包后文字继承 <a> 自身的青绿色，链接与文字都正常。
    """
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    for a in soup.find_all("a", href=True):
        for sp in a.find_all("span"):
            sp.unwrap()  # 去掉 span 标签，保留其文字节点
    return str(soup)


def style_declaration(html):
    """文末声明节正文 + 末尾 url 链接 → 15px / #888888。

    规则（2026-10-17 用户要求）：
      * h2 为「开源协议与合规边界」「版权与侵权声明」时，其紧跟的 p 正文改灰字；
      * 文档最后一个 http(s) 链接所在的 p（文末仓库地址）也改灰字（含 <a> 去主题绿）。
    """
    # lxml 在某些解释器（如 homebrew python）里没装，自动回退 html.parser
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    for h2 in soup.find_all("h2"):
        if h2.get_text(strip=True) not in DECL_HEADINGS:
            continue
        node = h2.next_sibling
        while node:
            name = getattr(node, "name", None)
            if name == "h2":
                break  # 进入下一节，停止
            if name in ("p", "section", "div"):
                style = node.get("style") or ""
                if "margin:0;padding:0" in style:
                    break  # 遇到 footer 包裹标记，停止（不污染 footer）
                for el in [node] + node.find_all(True):
                    _restyle_decl(el)
            node = node.next_sibling
    # 文末「项目地址」链接 → 灰字。
    # 注意：必须跳过公众号文章链接（mp.weixin.qq.com），否则推荐阅读/对比内联里
    # 最后一条会被误当成"文档最后一个链接"改成灰色，和其他推荐条目样式不一致
    # （2026-12-05 踩坑）。
    links = [a for a in soup.find_all("a", href=re.compile(r"^https?://"))
             if "mp.weixin.qq.com" not in (a.get("href") or "")]
    if links:
        p = links[-1].find_parent("p")
        if p is not None:
            for node in [p] + p.find_all(True):
                _restyle_decl(node)
    return str(soup)


def style_recommend(html):
    """文末「推荐阅读」区块的链接条目 → 14px 小字（弱于正文 16px 的辅助引流块）。

    规则（2026-12-19 用户要求「推荐阅读字体再小些」）：
      * h2 为「推荐阅读」时，其后各链接条目的 p/a 字号统一改 14px；
      * 遇到下一个 h2 或 footer 包裹标记（margin:0;padding:0）即停，不污染其它区块。
    纯文字条目、无 inline style 的节点也补上 14px，避免被主题默认 16px 覆盖。
    """
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    for h2 in soup.find_all("h2"):
        if h2.get_text(strip=True) != "推荐阅读":
            continue
        node = h2.next_sibling
        while node:
            name = getattr(node, "name", None)
            style = node.get("style", "") if name else ""
            if name == "h2" or "margin:0;padding:0" in style:
                break  # 下一节 / footer 包裹标记，停止
            if name in ("p", "section", "div", "ul", "ol", "li"):
                for el in [node] + node.find_all(True):
                    s = el.get("style") or ""
                    s = re.sub(r"font-size:\s*\d+px", "font-size:14px", s)
                    if "font-size:" not in s:
                        s = (s + "; font-size:14px").strip("; ")
                    el["style"] = s
            node = node.next_sibling
    return str(soup)


# 图片底衬样式唯一事实源：18_ScreenCapture/screen-capture-tool.html（2026-12-26 用户定方案 B）
# 运行时解析其中的 MESH 色板与 getPadding() 自动留白公式，18 侧零改动、保持自包含可分发。
# 解析失败时退回下方保守兜底值，保证渲染不中断。
CAPTURE_TOOL_HTML = "/Users/liulei/Product/ATOM/18_ScreenCapture/screen-capture-tool.html"
FALLBACK_MAT_COLORS = [
    "#F2F6FA", "#FBF6EE", "#F2F8F3", "#FDF2F4", "#F5F2FB",
    "#EDF6F8", "#FAF3EC", "#F0F4F9", "#F7F3EC", "#EEF7F5",
]
FALLBACK_PAD_MIN, FALLBACK_PAD_RATIO = 20, 0.06


def _load_mat_style():
    """从 18_ScreenCapture 解析 (colors, pad_min, pad_ratio)。"""
    colors, pad_min, pad_ratio = list(FALLBACK_MAT_COLORS), FALLBACK_PAD_MIN, FALLBACK_PAD_RATIO
    try:
        txt = open(CAPTURE_TOOL_HTML, encoding="utf-8").read()
        m = re.search(r"const\s+MESH\s*=\s*\[(.*?)\]\s*;", txt, re.S)
        if m:
            uniq = list(dict.fromkeys(re.findall(r"#[0-9a-fA-F]{6}", m.group(1))))
            if uniq:
                colors = uniq
        g = re.search(r"Math\.max\(\s*(\d+)\s*,\s*Math\.min\([^)]*\)\s*\*\s*([\d.]+)\s*\)", txt)
        if g:
            pad_min, pad_ratio = int(g.group(1)), float(g.group(2))
    except Exception as e:
        print(f"[WARN] 读取 18_ScreenCapture 样式失败，使用兜底: {e}")
    return colors, pad_min, pad_ratio


def _img_size(src):
    """从 data:image/...;base64 解析图片 (宽,高)（px），失败返回 None。"""
    if not src or not src.startswith("data:image/"):
        return None
    try:
        raw = base64.b64decode(src.split(",", 1)[1])
        with Image.open(io.BytesIO(raw)) as im:
            return im.size
    except Exception:
        return None


_MESH_SCHEME_RE = re.compile(
    r"\{\s*n:\s*'([^']*)'\s*,\s*base:\s*'(#[0-9a-fA-F]{6})'\s*,\s*b:\s*\[(.*?)\]\s*\}", re.S)
_MESH_BLOB_RE = re.compile(
    r"\[\s*'(#[0-9a-fA-F]{6})'\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\]")


def _load_mesh_schemes():
    """从 18_ScreenCapture 解析完整 MESH 渐变方案列表。

    每套 = {n:名称, base:底色, blobs:[(颜色, x%, y%, 半径比)]}，
    与 18 的 paintMesh() 同构：底色上叠 4 个 radial-gradient 色团。
    解析失败返回 []，由调用方退回纯色兜底。
    """
    try:
        txt = open(CAPTURE_TOOL_HTML, encoding="utf-8").read()
        m = re.search(r"const\s+MESH\s*=\s*\[(.*?)\]\s*;\s*\n", txt, re.S)
        if not m:
            return []
        out = []
        for sm in _MESH_SCHEME_RE.finditer(m.group(1)):
            blobs = [(c, float(x), float(y), float(r))
                     for c, x, y, r in _MESH_BLOB_RE.findall(sm.group(3))]
            if blobs:
                out.append({"n": sm.group(1), "base": sm.group(2), "blobs": blobs})
        return out
    except Exception as e:
        print(f"[WARN] 解析 MESH 渐变方案失败，退回纯色: {e}")
        return []


def _pick_article_mats(schemes, n=3):
    """篇级固定 n 套双色渐变配色。

    2026-12-27 用户明确：一篇文章不必每张图不同配色，**整篇固定 3 种渐变底衬，
    所有图片循环复用**。每套从一篇随机抽中的 MESH 方案里取 2 个不同颜色 + 固定
    角度，选好后整篇不再变（同一篇文章内 3 种渐变完全一致）。
    """
    mats = []
    used = set()
    for _ in range(n):
        pool = [s for s in schemes if id(s) not in used] or schemes
        s = random.choice(pool)
        used.add(id(s))
        cols = list(dict.fromkeys(c for c, *_r in s["blobs"]))
        if len(cols) >= 2:
            a, b = random.sample(cols, 2)
        else:
            a, b = s["base"], cols[0] if cols else s["base"]
        angle = random.choice([120, 135, 150, 160, 200, 215])
        mats.append((a, b, angle))
    return mats


def _mat_bg_css(a, b, angle):
    """双色 linear-gradient：a 0% → b 100%，a 兜底 background-color。"""
    return (f"background-color:{a}; "
            f"background-image:linear-gradient({angle}deg,{a} 0%,{b} 100%); "
            f"background-repeat:no-repeat;")


# 微信正文显示宽约 677px。按原图短边 ×6% 算留白时，高清大图（短边 800~1000+）
# 会得出 50~62px 的 padding，观感过大且各图缩放比例不同、大小不一（2026-12-27 用户反馈
# ModbusScope 一篇「衬底四周很大、底部比顶部大」）。改为显示归一：不管原图多大，
# 让每张图在微信里呈现出的底衬四边一致 ≈ MAT_DISPLAY_PAD px，上下左右对称。
MAT_DISPLAY_PAD = 12
MAT_DISPLAY_W = 677


def style_image_mat(html):
    """给正文每张图片加「渐变底衬 + 均匀留白 + 圆角」（2026-12-27 三色循环定稿版）。

    做法：在承载 <img> 的 <p> 上追加 padding + 渐变背景 + border-radius，
    并给 <img> 自身加 border-radius，使图片像放在一张圆角渐变色卡上。
    * 背景从 18_ScreenCapture/screen-capture-tool.html 实时解析（方案 B 单一事实源）：
      MESH 14 套色板。**一篇固定 3 种双色 linear-gradient，所有图片循环复用**
      （2026-12-27 用户明确：不必每张图不同配色，选 3 种重复用即可）；
      渐变迭代史：MESH 单色纯色 → 4 色 radial（似纯色）→ 4 色 linear（太乱）→ 双色。
      解析失败退回 FALLBACK_MAT_COLORS 纯色。
    * 留白按显示宽度归一：pad = clamp(12 × 原图宽/677, 10, 36)，四边一致。
    * 防底部空隙：p 加 font-size:0（p 内只有 img，inline 图基线空隙随字号归零），
      img 加 vertical-align:bottom——display:block 会被微信编辑器白名单剥掉，
      这两个属性在公众号粘贴后可保留（2026-12-27 用户反馈「底部仍比其他三边大」）。
    * 遇到 footer 包裹标记（margin:0;padding:0）跳过，不污染 footer 的「完」；
    * 底衬只作用于正文图片，不改变图片本身尺寸与 src。
    """
    schemes = _load_mesh_schemes()
    if not schemes:
        schemes = [{"n": f"fallback{i}", "base": c,
                    "blobs": [(c, .5, .5, .7), (c, .8, .3, .7)]}
                   for i, c in enumerate(FALLBACK_MAT_COLORS)]
    mats = _pick_article_mats(schemes, 3)
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")
    idx = 0
    for img in soup.find_all("img"):
        p = img.find_parent("p")
        if p is None:
            continue
        ps = p.get("style") or ""
        if "margin:0;padding:0" in ps:
            continue  # footer 包裹标记，跳过
        a, b, angle = mats[idx % len(mats)]
        idx += 1
        size = _img_size(img.get("src") or "")
        pad = (max(10, min(36, round(MAT_DISPLAY_PAD * size[0] / MAT_DISPLAY_W)))
               if size and size[0] > 0 else MAT_DISPLAY_PAD)
        bg = _mat_bg_css(a, b, angle)
        ps = re.sub(r"background(?:-color|-image)?:\s*[^;]+;?", "", ps)
        ps = re.sub(r"border-radius:\s*[^;]+;?", "", ps)
        ps = re.sub(r"padding:\s*[^;]+;?", "", ps)
        ps = re.sub(r"font-size:\s*[^;]+;?", "", ps)
        ps = (ps.rstrip("; ")
              + f"; padding:{pad}px; {bg} border-radius:12px; font-size:0;").strip("; ")
        p["style"] = ps
        is_ = img.get("style") or ""
        is_ = re.sub(r"border-radius:\s*[^;]+;?", "", is_)
        is_ = re.sub(r"margin:\s*[^;]+;?", "", is_)
        is_ = re.sub(r"vertical-align:\s*[^;]+;?", "", is_)
        is_ = (is_.rstrip("; ")
               + "; margin:0 auto; vertical-align:bottom; border-radius:8px;").strip("; ")
        img["style"] = is_
    return str(soup)


def inline_local_images(md_text: str, base_dir: str) -> str:
    """把 md 中的本地图片路径引用（相对/绝对路径，非 http/data）内联为 base64 data URI。

    2026-12-23 用户明确：md 一律用路径引用而非 base64 内嵌（省 token），
    渲染时在此统一内联，发布流程（粘贴自动上传）不变。
    """
    def repl(m):
        alt, path = m.group(1), m.group(2).strip()
        if path.startswith(("http://", "https://", "data:")):
            return m.group(0)
        p = pathlib.Path(path)
        if not p.is_absolute():
            p = pathlib.Path(base_dir) / p
        if not p.is_file():
            print(f"[WARN] 图片不存在，保留原引用: {p}")
            return m.group(0)
        ext = p.suffix.lstrip(".").lower()
        ext = {"jpg": "jpeg"}.get(ext, ext)
        data = base64.b64encode(p.read_bytes()).decode()
        print(f"[inline] {p.name} ({len(data)//1024}KB b64)")
        return f"![{alt}](data:image/{ext};base64,{data})"

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl, md_text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True,
                    help="文章 md 绝对路径（自动复制到 06 根），或已在 06 根的相对文件名")
    ap.add_argument("--theme", default="qbitai")
    ap.add_argument("--footer", default="footer.html",
                    help="v2 默认 footer.html；传空字符串表示不加 footer")
    ap.add_argument("--port", type=int, default=8901)
    a = ap.parse_args()

    os.chdir(NA)

    md = a.md
    if os.path.isabs(md):
        stem = re.sub(r"[^\w\u4e00-\u9fff-]", "_", pathlib.Path(md).stem)
        src_text = open(a.md, encoding="utf-8").read()
        # 本地路径图片 → base64 内联（相对 md 所在目录解析），再拷入 06 根
        src_text = inline_local_images(src_text, os.path.dirname(os.path.abspath(a.md)))
        md = f"_tmp_{stem}.md"
        open(f"{NA}/{md}", "w", encoding="utf-8").write(src_text)
    print(f"[render] md={md} theme={a.theme} footer={a.footer or '(none)'}")

    env = {**os.environ, "PORT": str(a.port)}
    proc = subprocess.Popen(["python3", "render_server.py"], cwd=NA, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    try:
        from playwright.sync_api import sync_playwright
        url = (f"http://127.0.0.1:{a.port}/render-harness.html"
               f"?theme={a.theme}&md={md}")
        if a.footer:
            url += f"&footer={a.footer}"
        url += "&save=/__save"
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome", headless=True)
            pg = b.new_page(viewport={"width": 720, "height": 1280})
            pg.goto(url, wait_until="domcontentloaded")
            saved = False
            for _ in range(90):
                try:
                    if pg.evaluate("() => window.__saved === true"):
                        saved = True
                        break
                except Exception:
                    pass
                time.sleep(1)
            pg.wait_for_timeout(1200)
            b.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    if not saved:
        print("[FAIL] 渲染未保存（检查 md 路径是否是 06 根相对路径）")
        return 1

    h = open(f"{NA}/wf.html", encoding="utf-8").read()
    h = style_declaration(h)  # 文末声明节 + url → 15px / #888888
    h = style_recommend(h)    # 推荐阅读条目 → 14px 小字（2026-12-19）
    h = style_image_mat(h)    # 正文图片 → 随机色+自适应留白圆角底衬（2026-12-26，单一事实源 18_ScreenCapture）
    h = unwrap_link_spans(h)  # 链接内英文 span 解包，避免微信加文档图标
    open(f"{NA}/wf.html", "w", encoding="utf-8").write(h)
    n_img = len(re.findall(r"<img", h))
    n_webp = len(re.findall(r"data:image/webp", h))
    print(f"[ok] wf.html 生成完毕：{n_img} 张图（webp {n_webp} 张，发布时自动转 PNG）")
    for k in ("关于作者", "加作者好友", "往期推荐", "支持一下"):
        print(f"     {k}: {'有' if k in h else '—'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
