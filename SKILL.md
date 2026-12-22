---
name: doubao-emojigo
description: 表情工坊（doubao-emojigo）——微信动态表情包流水线（默认用豆包电脑版内置生图 Seedream 5.5，自带 85 条默认选题池）：用户说一句「用 doubao-emojigo 做一套 XX 主题的表情包」，Agent 自行策划角色与 24 个动态表情（没给主题时从默认选题池按时令节日优先 + 类别轮换自动选一条），只用 6 张图完成——图0 干净半身定妆照（1:1，全套唯一形象基准）、图1 2×2 定妆照（1:1，绿幕抠出 cover/icon 与 12 张 750×400 横幅）、图2/图3/图4 三张 4 行×6 列宫格（3:2，每张 8 个表情 × 3 帧）、图5 2:1 赞赏合图（tip_guide 750×560 / tip_thanks 750×750）；本地脚本负责角色配置校验、生成 6 份生图提示词、把宫格切片成 24 个 ≤60KB 的 GIF、绿幕抠图、总览图/预览页、上传填写内容.txt 与 zip 上传包并产出 12 项验收报告。当用户提到「doubao-emojigo / 表情工坊 / 做一套 XX 表情包 / 今天做什么表情包 / 跑表情包流水线 / 微信表情包 / 动态表情包 / 表情包上传包」时使用。在豆包电脑版里默认用内置生图 Seedream 5.5，无需指定模型；在 WorkBuddy 等没有 Seedream 5.5 的宿主里，先让用户指定可用的生图模型。
---

# doubao-emojigo（表情工坊）· 微信动态表情包流水线

一套 **24 个动态表情**（每个 3 帧、240×240、纯白底、≤60KB）只用 **6 张生图**。用户只需要说一句：**「用 doubao-emojigo 做一套 数学老师 的表情包」**，Agent 按下面流程从选题策划一路做到成品交付。

| 图 | 内容 | 比例 / 建议宽高 | 豆包电脑版实测 | 产物 |
|---|---|---|---|---|
| 图0 | 单张干净半身定妆照（纯白、无字、无分格、无道具） | 1:1 / 1536×1536 | 1536×1536 | 全套唯一形象基准 |
| 图1 | 2×2 定妆照：上左全身绿幕 / 上右头部特写绿幕 / 下左室内场景 / 下右室外场景 | 1:1 / 1536×1536 | 1536×1536 | `cover.png`(240) `icon.png`(50) `banners/`(12×750×400) |
| 图2 | 表情 01–08 宫格，**4 行 × 6 列**（每行左 3 格=表情 A 的 3 帧，右 3 格=表情 B 的 3 帧） | 3:2 / 1872×1248 | 1881×1254 | `gif/01..08.gif` |
| 图3 | 表情 09–16 宫格，同上 | 3:2 / 1872×1248 | 1881×1254 | `gif/09..16.gif` |
| 图4 | 表情 17–24 宫格，同上 | 3:2 / 1872×1248 | 1881×1254 | `gif/17..24.gif` |
| 图5 | 2:1 赞赏合图：左引导（气泡字）/ 右致谢（气泡字） | 2:1 / 1872×936 | 2172×1086 | `tip_guide.jpg`(750×560) `tip_thanks.jpg`(750×750) |

## 生图通道（重要）
- **豆包电脑版（默认，首选）**：用内置生图，模型 **Seedream 5.5**，**不需要向用户确认或指定生图模型**，直接按 `gen_plan.json` 的 `w`/`h` 与提示词生图。1:1 固定 1536×1536、3:2 ≈1881×1254、2:1 ≈2172×1086，内置通道没有 4K。
- **其他宿主（如 WorkBuddy、没有 Seedream 5.5 的环境）**：本 skill 不绑定模型，但在开始生图前**必须先问用户：用哪个生图模型 / 生图工具**。换用的模型需要满足：支持生成 1:1 ≥1500²、3:2 ≥1872×1248、2:1 ≥1872×936 的图，且支持「传参考图 URL（图0）」；提示词照 `gen_plan.json` 对应 txt 原文传，宫格文字要求「模型直接写中文大字」。其余步骤与本地脚本完全一样。
- 本 skill 的脚本不调用任何生图 API；不要走「图片编辑 / 重绘」通道做宫格（文字更差）。

## 环境依赖（开始前先检查）
- 只需要 **Python 3 + Pillow + numpy**，**不需要 Node.js**，不需要任何 API key。
- 自检命令：`python scripts/pipeline.py check`。
- 找不到 `python` 时依次试 `py` / `python3`；缺库执行 `python -m pip install pillow numpy`；装不上就直接告诉用户「需要先装 Python 3 和 pillow、numpy」并停止，不要跳过本地后处理硬交半成品。

## 输出目录
- **默认**：`<当前工作目录或项目目录>/emoji-output/<char_id>/`（脚本 `--out-dir` 省略时的默认值）。`char.json` 也放进这个目录，一套表情的所有文件都在里面。
- **用户指定了目录**（如「放到 D:\我的表情\数学老师」）：`--out-dir` 就用该目录，其余不变。

## 目录
- `scripts/pipeline.py`：`check` / `topics` / `prompts` / `build` / `verify`。
- `assets/topic_pool.json`：**默认选题池**（85 条：节日 23 / 职业 24 / 校园 10 / 生活 10 / 恋人角色 18；含 5 个语气种子、节日窗口、used 状态）。用户没给主题时从这里选，用 `python scripts/pipeline.py topics` 查看推荐。
- `references/char-schema.md`：**写角色配置前读**——`char.json` 字段、24 个表情的写法、校验规则、策划经验。
- `references/seedream-notes.md`：**生图前读**——豆包内置生图分辨率实测、参考图用法、提示词避坑、绿幕特性、免费额度。
- `references/upload-spec.md`：**验收/交付前读**——平台规格表、上传对照、提交前人工确认项。
- `examples/chars/new-years-eve.json`：完整示例角色（跨年小闹钟，24 个表情）。
- `examples/output/new-years-eve/`：整套示例成品（6 张原图、24 个 GIF、`index.html`、`上传填写内容.txt`、`*_上传包.zip`、`验收报告.txt`）。

## 工作流

0. **选题 + 写 `char.json`**（先判断用户属于哪种说法）：
   - **用户指定了主题**（如「帮我做一套 数学老师 / 中国人能飞 的表情包」）→ 忽略选题池、不消耗池子。先自行策划：围绕这个主题定一个角色形象（外观、配色不含绿色）+ 拟人化角度，再展开 24 个贴合主题的表情（`char_id` 取英文短横线，如 `math-teacher`），写到输出目录 `char.json`。
   - **用户让 Agent 自己定**（如「你自己策划一下，帮我做一套表情包」「随便做一个」「今天做什么表情包」）→ 运行 `python scripts/pipeline.py topics`，取推荐的**第 1 条**（当天在节日窗口内的时令题优先；否则按「节日→职业→校园→生活→恋人角色」轮换，优先 used 最少的类别），读它的 `character`（外观）/ `angle`（角度）/ `seeds`（语气词）展开；`seeds` 只定语气场景，严禁照抄凑数。整套验收 12/12 PASS 后再执行 `python scripts/pipeline.py topics --use <id>` 标记已用（失败不标）。
   - 照 `references/char-schema.md` 写 `char.json`：`char_desc_clean`（**纯外观**，无动作词/手持道具词，结尾带「角色配色不含任何绿色」）、`tips`、`upload`、正好 24 个 `expressions`（紧贴主题场景，`text` 1–4 个汉字不重复，`frames` 用 `→` 分 4 段：起始→过程→高潮→回弹，`text_motion` 三选一）。写到输出目录 `char.json`。
1. **环境自检**：`python scripts/pipeline.py check`；按上面「环境依赖」处理。
2. **生成 6 份提示词**：`python scripts/pipeline.py prompts --char <out_dir>/char.json --out-dir <out_dir>`。产出 `prompt_0_img0.txt` … `prompt_5_tips.txt` + `gen_plan.json`（每张图的宽高建议、参考图、保存文件名）。提示词原文照传，不要缩写。
3. **逐张生图**：顺序固定 **图0 → 图1 → 图2 → 图3 → 图4 → 图5**。图0 纯文生图、不带参考图；**图1–图5 的参考图都用图0 返回的图片 URL**。每张生成后下载到 `<out_dir>/`，文件名严格用 `gen_plan.json` 里的：`_img0.png` `_img1.png` `_img2_gridA.png` `_img3_gridB.png` `_img4_gridC.png` `_img5_tips.png`。（豆包电脑版默认 Seedream 5.5；其他宿主先问用户用哪个模型。）
4. **本地后处理 + 验收**：`python scripts/pipeline.py build --char <out_dir>/char.json --out-dir <out_dir>`。依次：图0 量化自检 → 图1 双规则绿幕抠图（bbox 裁切居中）→ 三张宫格切 24 个 GIF（帧差自检 + 自动降色数 ≤60KB）→ 图5 拆 `tip_guide.jpg` / `tip_thanks.jpg` → `_suite24_overview.png` / `index.html` → `上传填写内容.txt` → `<char_id>_上传包.zip` → `验收报告.txt`（12 项 PASS/FAIL）。只查不改用 `verify`。
5. **目检（不能省）**：看 `_suite24_overview.png` 核对 24 个配字；把每个 GIF 的 3 帧拼一行看动作是否在动、第 3 帧≠第 1 帧；逐格看配饰（帽子/眼镜/铃铛…）是否都在；`cover.png` / `icon.png` 叠深色棋盘格看有无绿边白边；看 `banners/` 与两张 `tip_*.jpg` 文字是否完整。**出错只改 `char.json` 对应帧描述、只重生成出错的那一张宫格**（其余 5 张复用），然后重跑 `build`。
6. **交付**：`index.html`（整套动图预览）、`<char_id>_上传包.zip`、`上传填写内容.txt`、`_suite24_overview.png`、`验收报告.txt`；说明 12/12 验收结论、输出目录与每个文件的用途。

## 硬约束
- 一套 = 6 张图（约 6 张豆包每日免费生图额度），重生成一张宫格 +1 张；不调用付费 API。
- 1:1 只有 1536×1536，不要指望 2K/4K；宫格一律用 3:2 的 4 行 × 6 列。
- 宫格提示词里不写 `R1C1` / `S2` / `P3` 之类代号；写明「4 行 6 列共 24 格，不要画成 6×6」「每格保留全部配饰」。
- 验收报告 12 项必须全部 PASS 才算完成。

详细规格与实测数据见 `references/`；许可 MIT（`LICENSE`）。