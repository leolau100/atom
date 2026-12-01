---
name: long-novel-commentary
description: |
  长篇小说解说全流程 skill：把网文/长篇小说（如《凡人修仙传》《主角》）逐节或整本改写成解说稿，
  用剪映本机音色分段配音，抓取影视/动画片段做横屏 16:9 混剪，烧字幕渲染成片，发布 B 站。
  固化了：评述型改写与去出处规范、字数/语速/时长换算、剪映草稿音色反查（含活力科普等）、
  SAMI 分段 TTS 拼接、yt-dlp 截取 B 站素材 + OpenCV 抽帧选镜 + 去原字幕、PIL 逐帧横版渲染
  （白字黑描边字幕 + 标题栏 + BGM 混音 + 字幕按字数权重对齐）。当用户要做「长篇小说解说」
  「整本书浓缩解说」「每 N 节合成一个 5000 字稿」「用草稿里的音色做样片」「动画原片混剪」
  「B 站横版解说视频」时使用。与 book-video-pipeline（每天一本书）是两条独立产线。
agent_created: true
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - WebFetch
  - WebSearch
---

# 长篇小说解说 · 全流程

> 与 `book-video-pipeline`（每天一本书，6000-7000 字 + 单张配图）是**两条独立产线**。
> 本 skill 专做长篇小说/网文解说：多篇逐节稿或整本浓缩稿 + 影视动画片段横屏混剪。
> 剪映侧 TTS 底层接口见 `jianying-editor-skill`；发布细则见 `novel-commentary-script` 的
> `references/bilibili-publish.md`（WeChatArticle 仓库 `长篇小说/skill/` 下）。

## 一、铁律

1. **任何变更立即推送**：写稿/改稿、建目录、改 skill/脚本、出音频/成片后，立即
   `git add -A && git commit -m "..." && git push origin <branch>`。ATOM 走 `master`，
   WeChatArticle 走 `main`，均只有 `origin` 一个远端。
2. **动工前先拉最新**：`bash "/Users/liulei/Product/WeChatArticle/十分钟读完一本书/scripts/pull_latest_skills.sh"`
   （走本地代理 127.0.0.1:7897，绝不用裸 `git pull`，SSH 22 端口会被拦）。
3. **稿件与成片归档到 WeChatArticle**：正本目录 `长篇小说/书籍/<书名>/`。音频/视频体积大，
   `书籍/.gitignore` 已排除 `*.mp3/*.mp4/*.ogg/*.wav`，提交时用 `git add -f` 强加需要的成片，
   md 文稿直接 add。
4. **去出处（发布前必做）**：删仓库/源码链接（GitHub/Gitee/GitCode）、删原作者真名（用「这位开发者」「作者」代称）、
   把「去 XX 点 Star/留言」改写成「评论区聊聊」。保留公众号名片与作者卡。不造假、不删技术事实。
   若正文含逐字代码/大段文案，保留一处最小署名或许可证说明（涉及 Apache NOTICE / GPL / AGPL）。
5. **音频大文件分段生成再拼接**，不要一次性把整本书丢给 TTS（会超时/失败）。
6. **一节一提交**：按线性大纲重做时，每写完一节解说稿立即 `git add + commit + push`，
   不等全批写完。commit 信息带节号与原著章节范围（如「重写第51-60节（原著51-60章）」）。

### 1.1 线性大纲重做工作流（节号与原著章节严格一一对应）

当发现分节稿的节号与原著章节不再一一对应（如「第51-60节」却覆盖原著51-70章、
「第101-110节」覆盖216-363章）时，按此流程重做：

1. **建线性大纲**：先生成 `00_245节线性大纲_原著1-2446章.md`，按**每10章一节**严格切分
   （第1节=1-10章……第245节=2441-2446章），每节含：原著起止章、所属卷、10章标题链、
   核心节点、现有压缩稿归属。这是重做的唯一基准，先建大纲再动稿。
2. **旧稿移 bak**：把节号与章节不对应的旧目录整体移到 `分节解说/bak/`（含 mp3/mp4），
   严格一一对应的前几节原位保留。移动用精确目录名，**不要用 `第1*` 这类通配符**
   （会误伤「第11-20节」等前序目录）。
3. **逐节重写**：每节目录命名 `第XX-YY节_原著第AA-BB章`，节号与章号对齐。
   正文只覆盖本节10章的大纲章节链，**严禁越界写下一节的情节**（如51-60节不能提前写
   火弹术/嘉元城，那是61-70章）。写完用 `grep -v '^$' | wc -m` 统计字数（目标5000-6000）。
4. **边界校验**：`grep` 检查无禁句、无下一节关键词、无直角引号。
5. **一节一提交**：见铁律 6。

> 素材来源：原文目录通常只有零星几节，主要靠线性大纲的「章节链+核心节点」+ bak 旧稿里
> 对应章节的内容扩写。写前先读大纲该节与相邻节，确保衔接与边界。

## 二、文稿

### 2.1 字数 / 语速 / 时长换算

| 口径 | 语速 | 3 小时字数 | 用途 |
|---|---|---|---|
| 快语速口播 | 350 字/分 | 约 6.3 万字 | 整本浓缩稿 |
| 活力科普实测 | 252 字/分 | 约 4.5 万字 | 本音色实际口径 |

- 换算公式：字数 = 分钟数 × 语速；时长 = 字数 / 语速。
- 每 10 节约 5000 字 ≈ 21 分钟（活力科普 252 字/分）。全书 2446 章按此口径约 85 小时。
- 落笔前先按篇幅规划分几篇、每篇多少字，写完用脚本统计实际字数，不凭感觉。
- 统计口径：正文含标点、不含标题与空行。

### 2.2 改写规范（评述型，避免侵权）

- **事实可讲，表达不可抄**：情节骨架（谁、在哪、发生什么、结果）是事实；场景描写换成自己的话，
  不用作者的比喻/拟声/独创措辞；对话一律转述。
- **每篇要有解说者自己的判断、串联、分析**——这是原创部分，也是不侵权的根本。
- 禁止整段照搬、禁止连续使用原文句式。自查：随机抽三段，分不清是原文还是稿子就重写。
- 场景用自己话写，不照搬任何原文句式；对话一律转述。
- 版权红线详见 `novel-commentary-script` skill（WeChatArticle `长篇小说/skill/SKILL.md`）。

### 2.3 口播腔调

- 短句口语化，每句不超过 25 字，长句拆开。
- 开头第一句直接抛最抓人的画面，不用引子、不要「大家好」。
- 事实叙述与解说者点评交替：讲完一段情节跟一两句有观点的分析。
- 结尾一句有力收束，不写「我们下期见」「这就是第 X 节」套话。
- 禁用直角引号 `「」`（字幕切片会切成孤立句导致 TTS 40402002），引用改叙述或书名号。
- 不写出版信息、繁体字、中英混杂词；不写「这一节」「本稿」「全书多少节」等元信息。
- 多篇融合成单篇全稿时：去掉篇号标题和各篇末尾小结，用场景过渡句连接。

### 2.4 常用禁句自查

`先看清一件事 / 我们先来 / 注意看 / 记住 / 接下来我们 / 那一段写得特别好 /
我印象很深的是 / 我们下期见 / 大家好我是 / 这一节 / 本稿 / 出版于 / 首版 / 出版社`

## 三、音色与 TTS

### 3.1 剪映草稿音色反查（用户说「用草稿里的音色」时）

草稿 `draft_info.json` 是加密的，但音色线索能挖到：

1. 草稿目录 `~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/<草稿名>/`，
   `key_value.json` 是**明文**，列全部候选音色；`materialName` 就是音色中文名。
   直接问用户「草稿里用的音色叫什么名字」最快，不要靠猜。
2. 拿到音色名后，用素材 ID 反查 voice_type：
   `User Data/Cache/ressdk_db/*/rp.db` 的 `http_cache` 表，响应体双层转义后
   （`body.replace('\\\\\\"','"').replace('\\"','"')`），在 ID 附近 3000 字内找 `voice_type` 字段。
3. 已确认音色对照（写入 skill 备查）：

| 音色中文名 | 素材 ID | voice_type（SAMI speaker） | 实测语速 |
|---|---|---|---|
| 活力科普 | `7575125556178603307` | `saturn_zh_male_huolizhengtai2` | 252 字/分 |

- 其他音色参考 `jianying-editor-skill/data/tts_speakers_*.csv`。

### 3.2 分段 TTS 生成（SAMI）

调用 `~/.workbuddy/skills/jianying-editor-skill/scripts/universal_tts.py` 的
`generate_voice_with_meta(text, out_path, speaker, backend='sami', allow_fallback=False)`。

- 按约 400 字切块（按段落聚合，不切断句子），逐块生成 ogg，再拼接。
- 环境：`cd ~/.workbuddy/skills/jianying-editor-skill/scripts && JY_SKILL_SCRIPTS="$PWD" python3 ...`。
- 拼接：`ffmpeg -f concat -safe 0 -i <(for f in seg*.ogg; do echo "file '$f'"; done) -c:a libmp3lame -q:a 4 out.mp3`。
- 活力科普语速偏慢（252 字/分）；若要压时长用 `atempo`（约 1.4 倍压到 350 字/分），会略损音质，需用户确认。
- 参考脚本：`scripts/tts_long.py`。

## 四、素材获取（影视/动画原片）

1. **下载参考视频片段**（B 站，用 yt-dlp 免登录）：
   ```bash
   yt-dlp --no-warnings --download-sections "*0-360" \
     -f "bv*[height<=720]+ba/b[height<=720]" --merge-output-format mp4 \
     -o "/tmp/ref.%(ext)s" "https://www.bilibili.com/video/BV..."
   ```
2. **抽帧网格选镜头**：OpenCV 按秒抽帧，拼成 grid 用 ViewImage 看，挑贴合文稿的镜头时间点。
3. **去原字幕 + 居中裁 16:9**（参考视频自带烧录字幕必须裁掉，否则和自己的字幕重影）：
   ```python
   h, w = fr.shape[:2]
   fr = fr[:h-78, :]              # 裁掉底部字幕条（按实际调整）
   ch, cw = fr.shape[:2]
   tw = int(ch*16/9); x0 = (cw-tw)//2
   fr = cv2.resize(fr[:, x0:x0+tw], (1920, 1080))
   ```
4. **静态图背景版**：用抽出的干净帧轮播（1 分钟 demo 够用）；**横版混剪版**：按镜头池缓慢推进。
5. 用户明确「不考虑版权问题、用原视频剪辑版本」时才用动画/剧集原片；否则提示侵权风险或改 AI 生成画面。
6. 参考脚本：`scripts/fetch_clips.py`。

## 五、视频渲染（横屏 16:9，B 站）

- 规格：**1920×1080 横屏**，15–24 fps，h264 + aac。B 站投稿比例。
- 逐帧渲染用 PIL（`ffmpeg` 精简版无 drawtext/libass，不要依赖字幕滤镜），
  通过 rawvideo 管道喂给 ffmpeg：
  ```bash
  ffmpeg -y -v error -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r 15 -i - -i 配音.mp3 \
    -stream_loop -1 -i bgm.mp3 \
    -filter_complex "[1:a]aresample=48000,adelay=1000|1000[a1];[2:a]aresample=48000,volume=0.06[a2];[a1][a2]amix=inputs=2:duration=first[aout]" \
    -map 0:v -map "[aout]" -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p \
    -c:a aac -b:a 128k -t DUR out.mp4
  ```
- 字幕：**白字黑描边，居中偏下**（`anchor='mm', stroke_width=4~5, stroke_fill=(8,8,8)`）。
- 顶部标题栏（半透明黑底 + 书名 + 副标题），右下角音色标注。
- 字幕对齐：整段配音按句子切分（按 `。！？` 断句，长句再按 `，、` 切到 ≤26 字），
  按字数权重分配该段时长，逐句算起止时间；渲染时用二分查找当前句。
- 背景：多张图轮播（静态版，IMG_SEC≈22 秒/张）或镜头池慢切（混剪版，每镜头 3-5 秒缓慢推进）。
- 字体：`/Applications/VideoFusion-macOS.app/Contents/Resources/Font/SystemFont/zh-hans.ttf`。
- BGM：`十分钟读完一本书/assets/bgm/sakartvelo-daydreamer-piano-music-358052.mp3`（volume 0.06-0.08）。
- 参考脚本：`scripts/render_horizontal.py`（动画原片慢切）、`scripts/render_static.py`（静态图轮播）、`scripts/render_gallery.py`（**图集版：国风 AI 插画 + Ken Burns 运镜 + 交叉淡入淡出 + 弹窗注释**）。
- 渲染耗时：21 分钟成片约 2 万帧，PIL 逐帧需数分钟，用 `run_in_background` + TaskOutput 等。

### 5.1 图集版（无版权风险的纯 AI 插画路线）

找不到合适影视素材、或要规避版权/下架风险时用这条线，一张不剪原片也能出片。

- 画面：**8–10 张同一画风插画**（国风水墨/工笔），单图 ≥2304×1296 才撑得住推拉；
  画风一致性优先于数量——prompt 里必须整段复用同一份"统一画风"描述，并禁止文字/水印/现代物件。
- 运镜：每镜 6–8s，缓慢 zoom 1.00→1.07 或 ±2% 平移，**用 PIL `Image.AFFINE` 亚像素裁切**
  （`crop` 取整会肉眼可见一帧一跳）；一张图一个镜头，不要叠花哨特效。
- 转场：**交叉淡入淡出 0.6–0.8s，全程禁止硬切**；`Image.blend` 在重叠区按进度混两帧。
- 字幕：白字黑描边居中偏下；超过 13 字自动折两行并降字号，别让长句压到画面主体。
- 弹窗注释：关键节点 2–3 处，深色圆角卡 + 金色竖条 + 小标题/正文，锚定命中关键词的那句字幕，
  淡入上滑 0.3s，停留 3–4s。
- 音效：场景切换可加极轻氛围层（风/钟/顿点），全部程序化生成（numpy 写 wav），
  免素材版权问题；音量压在 `volume 0.05` 一档，只当气口，不要抢口播。
- BGM 底噪 `volume 0.10`（≈-20dB），结尾 1.6s 淡出；`amix normalize=0` + `alimiter=limit=0.95` 防削波。
- 参数：`XF/LEAD/TAIL`、弹窗关键词、运镜池都写在 `render_gallery.py` 顶部 CONFIG，
  换片只改 CONFIG + 换图，不动渲染逻辑。
- 产出的插画顺手归档到 `书籍/<书名>/assets/gallery/`，作为后续同类题材的素材库种子（先查后建，省额度）。

#### 长片（20 分钟以上）性能优化路线

`render_gallery.py` 是单进程逐帧 PIL，跑 1000s 以上的长片会拖到十几分钟。长片改走
**时间轴 + 分段并行**三段式（`timeline_gallery.py` → `render_gallery_segmented.py` → `assemble_gallery.py`）：

1. **先建时间轴**（`timeline_gallery.py`）：稿子按句切分，按字数×语速累加出每句起止，
   再把句子分组成镜头（一图一镜），输出 `timeline.json`（sentences / shots / popups / total / xf）。
   校验项：镜头数 = 图数、最短 ≥12s、最长 ≤45s、平均 ≈25s，弹窗 6–8 处。
2. **分段并行渲染**（`render_gallery_segmented.py`）：每镜独立编码一个 mp4，8 进程并行。
   三个关键提速点，效果远超换库：
   - Ken Burns 用 `img.resize((W,H), box=(x0,y0,x1,y1))` **一次完成裁切+缩放**（亚像素、平滑），
     不要用 `Image.transform(AFFINE)` 全图重采样；
   - 暗角预计算成 uint16 乘数图，`arr*mask>>8` 一次乘，别每帧建渐变；
   - 字幕/页眉/页脚/弹窗先渲到小 RGBA 条带，再 `paste` 到帧上，避免全帧 alpha 合成。
   实测 51 镜 / 30777 帧 / 1231s 成片：**436s** 出全部分段（M 系列 8 核），单进程 PIL 需 3 倍以上。
3. **拼接混音**（`assemble_gallery.py`）：段列表 + concat `-c copy`（转场已烘进各段，无需再处理）→
   mux 配音/BGM。音频链**必须先 `aformat=channel_layouts=stereo:sample_rates=48000` 再 `loudnorm`**，
   否则 loudnorm 内部升采样会把 aac 输出成 96kHz 单声道。

出片体积控制：分段编码用 `-preset medium -crf 23` 只是中间产物；全片拼完再统一压一次
`-preset slow -crf 26 -tune stillimage`（静帧类素材的专用 tune），
实测 20.5 分钟 1080p 从 537MB → 328MB，画面无可察损失。

自检节奏：先 `render_gallery_segmented.py one` 渲单段测速并抽帧看字幕/页眉，
再渲**前 5 镜拼 2 分钟预览**（含至少一处转场、一处弹窗），确认后 `full` 全量。


## 六、目录约定

以《凡人修仙传》为例（article root = WeChatArticle `长篇小说/`）：

```
书籍/凡人修仙传/
├── 解说稿.md                      # 整本浓缩全稿（6.3 万字，3 小时）
├── 试听样片_1分钟.mp3 / .md        # 音色试听
├── 试听样片_横版.mp4              # 横版动画混剪样片
├── 试听样片_1分钟_影视图版.mp4     # 静态影视截图版 demo
└── 分节解说/第01-10节/
    ├── 解说稿.md                  # 第 1-10 章合成稿（约 5000 字）
    ├── 解说.mp3                   # 完整配音（21 分钟）
    └── 解说视频.mp4               # 横屏成片
└── 分节解说/第11-20节/            # 图集版（§5.1）：5500-6000 字 / 20.5 分钟 / 44 张插画 / 8 处弹窗
    ├── 解说稿.md
    ├── 解说.mp3
    └── 解说视频.mp4
```

## 七、工作流（标准顺序）

1. 确认需求：整本浓缩 / 每 N 节合成；语速口径；音色（草稿里的还是指定）。
2. 写解说稿（§2），统计字数，归档 md。
3. 定音色（§3.1），生成配音（§3.2），归档 mp3。
4. 取素材（§4），挑镜头/背景。
5. 渲染横版成片（§5），抽帧抽查画面（字幕完整、无残留字幕条、比例 16:9）。
6. `present_files` 交付；`git add -f` 强加成片，commit + push（§1）。
7. B 站发布按 `novel-commentary-script` 的 `references/bilibili-publish.md` 执行
   （分区「知识」、声明含 AI 生成内容、标签单条 ≤4 字、合集管理、断点续投）。

## 八、依赖

- Python：`PIL`、`opencv-python (cv2)`、`opencc-python-reimplemented`（繁转简）。
- CLI：`ffmpeg`（本机精简版，无字幕滤镜，靠 rawvideo 管道）、`ffprobe`、`yt-dlp`。
- 字体/ BGM 路径见 §5。换机器时改脚本顶部配置区，不硬编码盘符。
