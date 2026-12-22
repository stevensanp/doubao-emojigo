# doubao-emojigo（表情工坊）· 微信动态表情包流水线（Seedream 5.5 / 豆包电脑版）

一套 24 个动态表情（240×240、3 帧 GIF、纯白底、≤60KB），只用 **6 张图** 生成：一张干净定妆照做唯一形象基准，一张 2×2 定妆照抠出封面 / 图标 / 12 张横幅，三张 **4 行 × 6 列** 宫格（每张 8 个表情 × 3 帧），一张 2:1 赞赏合图。生图交给豆包电脑版内置生图（Seedream 5.5），本地脚本负责提示词、切片、抠图、总览页、上传文案与验收报告。

![24 个表情总览](examples/output/new-years-eve/_suite24_overview.png)

## 怎么用（一句话）

在豆包电脑版里对 AI 说（两种说法都可以）：

> 用 doubao-emojigo 帮我做一套 中国人能飞 的表情包　← 用户指定主题：自己策划角色 + 24 个表情，按主题一步步做完

> 用 doubao-emojigo 你自己策划一下，帮我做一套表情包　← 用户没给主题：从默认选题池挑推荐第 1 条来做

Agent 会自己策划角色与 24 个表情 → 生成 6 份提示词 → 用**豆包电脑版内置生图（Seedream 5.5，默认，不用指定模型）**出 6 张图 → 本地切片/抠图/验收 → 把整套成品放到 `emoji-output/<char_id>/`（用户指定了目录就放到指定目录）。

**生图通道说明**：本 skill 默认走豆包电脑版内置生图 Seedream 5.5，用户不需要指定生图模型；如果在 WorkBuddy 等没有 Seedream 5.5 的宿主上安装使用，skill 会先让用户指定可用的生图模型/工具（需支持 1:1 ≥1500²、3:2 ≥1872×1248、2:1 ≥1872×936 且支持参考图 URL），其余流程与本地脚本完全一致。

**依赖**：只需要 Python 3 + Pillow + numpy（不需要 Node.js、不需要 API key）；开始前跑 `python scripts/pipeline.py check` 自检。

## 自带默认选题池（85 条）

`assets/topic_pool.json`：节日 23 / 职业 24 / 校园 10 / 生活 10 / 恋人角色 18，每条含角色外观、切入角度、5 个语气种子、节日窗口（`window`）与 `used` 状态。

- 用户给了主题（如「数学老师」「中国人能飞」）→ 忽略选题池，自己策划该主题的角色与 24 个表情；
- 用户让 Agent 自己定（如「你自己策划一下，帮我做一套表情包」「今天做什么表情包」）→ `python scripts/pipeline.py topics` 按「当天节日窗口内优先 → 节日/职业/校园/生活/恋人角色 轮换（used 最少的类别优先）」给出推荐，取第 1 条展开成 24 个表情；整套 12/12 PASS 后执行 `python scripts/pipeline.py topics --use <id>` 标记已用（写回 `used_at`，失败不标、可重试）。
- 支持 `--date 2026-12-30` 预看某天的时令题、`--category 校园` 只看某类、`--limit 0` 列全部、`--json` 机读。

## 为什么是 6 张图 / 4×6 宫格

旧版 WorkBuddy 流水线用 2 张 6×6 宫格装 24 个表情（12 个/张），靠的是 4096×4096 的 4K 出图。豆包电脑版内置生图（Seedream 5.5）实测 **1:1 固定 1536×1536**，3:2 返回 1881×1254——于是改成 **3 张 3:2 的 4 行 × 6 列宫格**：每张 8 个表情、每格裁后约 289×289，缩到 240 是下采样，比旧 6×6 在 1536 下每格 232 还要放大更合适。整套从 5 张变 6 张，换来了不依赖 4K。

| 图 | 内容 | 比例 | 产物 |
|---|---|---|---|
| 图0 | 单张干净半身定妆照（纯白、无字、无分格、无道具） | 1:1 | 全套唯一形象基准 |
| 图1 | 2×2 定妆照：全身绿幕 / 头部绿幕 / 室内场景 / 室外场景 | 1:1 | `cover.png` `icon.png` `banners/`×12 |
| 图2 | 表情 01–08，4 行 × 6 列（每行左 3 格 = 表情 A 的 3 帧，右 3 格 = 表情 B 的 3 帧） | 3:2 | `gif/01..08.gif` |
| 图3 | 表情 09–16，同上 | 3:2 | `gif/09..16.gif` |
| 图4 | 表情 17–24，同上 | 3:2 | `gif/17..24.gif` |
| 图5 | 2:1 赞赏合图：左引导（气泡字）/ 右致谢（气泡字） | 2:1 | `tip_guide.jpg` `tip_thanks.jpg` |

## 示例成品

示例角色「小闹钟跨年记」（`examples/chars/new-years-eve.json`）的整套产物在 [`examples/output/new-years-eve/`](examples/output/new-years-eve/)：

- 打开 `index.html` 看 24 个 GIF 的整套动效预览
- `new-years-eve_上传包.zip`：GIF×24 + cover + icon + 横幅×12 + 赞赏图×2 + 上传填写内容
- `上传填写内容.txt`：专辑名/介绍/关键词、赞赏语、24 条名称与含义、上传对照、提交前最后一眼
- `验收报告.txt`：12 项 PASS

| 赞赏引导图 `tip_guide.jpg` | 赞赏致谢图 `tip_thanks.jpg` |
|---|---|
| ![tip_guide](examples/output/new-years-eve/tip_guide.jpg) | ![tip_thanks](examples/output/new-years-eve/tip_thanks.jpg) |

## 快速开始

依赖：Python 3 + `Pillow` + `numpy`（不需要 Node.js）。

```bash
# 0) 环境自检（Python / Pillow / numpy）
python scripts/pipeline.py check

# 1) 用示例角色生成 6 份提示词（--out-dir 省略时默认 ./emoji-output/<char_id>/）
python scripts/pipeline.py prompts --char examples/chars/new-years-eve.json --out-dir runs/new-years-eve

# 2) 按 图0→图5 生图（豆包电脑版默认用内置生图 Seedream 5.5；其他宿主由用户指定模型）
#    宽高见 runs/new-years-eve/gen_plan.json；图1~图5 的参考图都用 图0 的图片 URL
#    生成后把 6 张图下载到 runs/new-years-eve/，文件名：
#    _img0.png _img1.png _img2_gridA.png _img3_gridB.png _img4_gridC.png _img5_tips.png

# 3) 本地后处理 + 12 项验收（全部 PASS 即成品）
python scripts/pipeline.py build --char examples/chars/new-years-eve.json --out-dir runs/new-years-eve

# 只跑验收
python scripts/pipeline.py verify --out-dir runs/new-years-eve
```

## 目录结构

```
doubao-emojigo/
├── SKILL.md                       # 给 AI Agent 的操作手册（Skill 定义）
├── scripts/pipeline.py            # check / topics / prompts / build / verify 五个子命令
├── assets/topic_pool.json         # 默认选题池（85 条，含节日窗口与 used 状态）
├── references/
│   ├── char-schema.md             # char.json 字段与写法
│   ├── seedream-notes.md          # 豆包内置生图分辨率实测、提示词避坑、额度说明
│   └── upload-spec.md             # 微信表情平台规格、上传对照与验收清单
├── examples/
│   ├── chars/new-years-eve.json   # 示例角色配置（24 个表情）
│   └── output/new-years-eve/      # 跑出来的整套成品
├── LICENSE  (MIT)
└── README.md
```

## 费用与额度

每套只消耗 **6 张生图**（图0–图5），全部走豆包电脑版内置生图的**每日免费生图额度**（当日用完次日重置），本仓库不含任何 API key、不调用付费接口。每天做一套 ≈ 6 张/天；重生成出错的那张宫格 +1 张。官方未公布每日免费额度具体张数，以豆包电脑版页面为准。

## 角色配置 `char.json` 怎么填

- `char_desc_clean`：**只写外观**（物种、脸、五官、配饰、服饰、配色、画风），不能出现「举着 / 捧着 / 拿着」等动作词和手持道具词，结尾必须带「角色配色不含任何绿色」。脚本会在生图前校验，不合格直接退出。
- `expressions`：正好 24 个。`text` 为 1–4 个汉字且不重复；`frames` 用 `→` 分 4 段（起始 → 过程 → 高潮 → 回弹，脚本取第 1/3/4 段）；`text_motion` 取 `rise_zoom` / `swing_sink` / `pop`；`usage` 写上传时的「含义/使用场景」。
- `tips`：赞赏引导语（5–15 字）、致谢语、两张图各自的场景描述。
- `upload`：专辑名（主推 + 备选）、介绍、分类、关键词、版权声明——会写进 `上传填写内容.txt`。

## 豆包电脑版生图实测要点

- 内置生图 1:1 固定 **1536×1536**（请求 2048、2880 或提示词写 2K 都一样）；3:2 返回 **1881×1254**；2:1 返回 **2172×1086**。没有 4K。
- 图0 必须干净（纯白底、无文字、无分格、无道具、无绿幕），后 5 张只借它的外观。
- 提示词里不要写 `R1C1` / `S2` / `P3` 之类代号，会被画进画面；用自然语言写每一帧的动作、文字动效和小装饰。
- 每格都写清「即使闭眼、眯眼也要保留全部配饰」；布局写明「4 行 6 列、共 24 格，不要画成 6×6 的 36 格」。
- 绿幕不一定是标准 #00FF00，脚本用「色距 + 绿色溢出」双规则抠图，再按主体裁切居中，去掉白边与绿边。
- 宫格文字由模型直接画，出图后必须逐格目检；单格出错就改 `char.json` 对应帧描述、只重新生成那一张宫格（8 个表情/张）。
- 不要用「图片编辑 / 重绘」通道做宫格，实测文字质量更差。

## 产出的平台规格

| 文件 | 规格 |
|---|---|
| `gif/01..24.gif` | 240×240，3 帧，200ms，纯白底，≤60KB |
| `cover.png` | 240×240 透明底 PNG |
| `icon.png` | 50×50 透明底 PNG |
| `banners/*.jpg` | 12 张 750×400，无文字 |
| `tip_guide.jpg` / `tip_thanks.jpg` | 750×560 / 750×750 |
| `上传填写内容.txt` | 专辑信息 + 赞赏设置 + 24 条含义 + 上传对照 + 提交前最后一眼 |
| `_suite24_overview.png` / `index.html` | 24 个表情总览 / 内嵌 GIF 的整套预览 |

## License

[MIT](LICENSE)