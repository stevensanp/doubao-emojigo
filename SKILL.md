---
name: emoji-worker
description: 微信动态表情包流水线（Seedream 5.5 · 豆包电脑版内置生图版）：一套 24 个 240×240 三帧 GIF 表情只用 6 张图完成——图0 干净半身定妆照（1:1，全套唯一形象基准）、图1 2×2 定妆照（1:1，绿幕抠出 cover/icon 与 12 张 750×400 横幅）、图2/图3/图4 三张 4 行×6 列宫格（3:2，每张 8 个表情 × 3 帧）、图5 2:1 赞赏合图（tip_guide 750×560 / tip_thanks 750×750）；本地脚本负责角色配置校验、生成 6 份生图提示词、把宫格切片成 24 个 ≤60KB 的 GIF、绿幕抠图、总览图/预览页、上传填写内容.txt 与 zip 上传包并产出验收报告。当用户提到「做一套表情包 / 跑表情包流水线 / 微信表情包 / 表情包上传包 / 动态表情 / 做一套 XX 主题表情包」，或要在豆包电脑版里用内置生图复刻 WorkBuddy 表情包流水线时使用。
---

# emoji-worker（表情工坊）· 微信动态表情包流水线（Seedream 5.5 / 豆包电脑版）

一套 **24 个动态表情**（每个 3 帧、240×240、纯白底、≤60KB）只用 **6 张生图**，全部由豆包电脑版内置生图（Seedream 5.5）生成；本 skill 的脚本不调用任何生图 API。

| 图 | 内容 | 比例 / 建议宽高 | 实测返回 | 产物 |
|---|---|---|---|---|
| 图0 | 单张干净半身定妆照（纯白、无字、无分格、无道具） | 1:1 / 1536×1536 | 1536×1536 | 全套唯一形象基准 |
| 图1 | 2×2 定妆照：上左全身绿幕 / 上右头部特写绿幕 / 下左室内场景 / 下右室外场景 | 1:1 / 1536×1536 | 1536×1536 | `cover.png`(240) `icon.png`(50) `banners/`(12×750×400) |
| 图2 | 表情 01–08 宫格，**4 行 × 6 列**（每行左 3 格=表情 A 的 3 帧，右 3 格=表情 B 的 3 帧） | 3:2 / 1872×1248 | 1881×1254 | `gif/01..08.gif` |
| 图3 | 表情 09–16 宫格，同上 | 3:2 / 1872×1248 | 1881×1254 | `gif/09..16.gif` |
| 图4 | 表情 17–24 宫格，同上 | 3:2 / 1872×1248 | 1881×1254 | `gif/17..24.gif` |
| 图5 | 2:1 赞赏合图：左引导（气泡字）/ 右致谢（气泡字） | 2:1 / 1872×936 | 2172×1086 | `tip_guide.jpg`(750×560) `tip_thanks.jpg`(750×750) |

## 目录
- `scripts/pipeline.py`：唯一脚本，三个子命令 `prompts` / `build` / `verify`。
- `references/char-schema.md`：**写角色配置前读**——`char.json` 字段、24 个表情的写法、校验规则。
- `references/seedream-notes.md`：**生图前读**——豆包内置生图分辨率实测、参考图用法、提示词避坑、绿幕特性、免费额度。
- `references/upload-spec.md`：**验收/交付前读**——平台规格表、上传对照、提交前人工确认项。
- `examples/chars/new-years-eve.json`：完整示例角色（跨年小闹钟，24 个表情）——新角色复制后改字段。
- `examples/output/new-years-eve/`：用它跑出来的整套成品（6 张原图、24 个 GIF、`index.html`、`上传填写内容.txt`、`*_上传包.zip`、`验收报告.txt`）。

## 前置
- Python 3 + `Pillow` + `numpy`（`pip install pillow numpy`）。
- 生图：豆包电脑版内置生图（Seedream 5.5），走**内置文生图 + 参考图 URL**，不要走「图片编辑/重绘」通道。

## 工作流

1. **写角色配置 `char.json`**（放交付目录或 `examples/chars/`）。照 `references/char-schema.md` 填：`char_desc_clean` 必须是纯外观（无动作词、无手持道具词、结尾「角色配色不含任何绿色」）；`expressions` 正好 24 个，`text` 1–4 个汉字不重复，`frames` 用 `→` 分 4 段（起始→过程→高潮→回弹，脚本取第 1/3/4 段）。
2. **生成 6 份提示词**：`python scripts/pipeline.py prompts --char <char.json> --out-dir <run_dir>`。产出 `prompt_0_img0.txt` … `prompt_5_tips.txt` + `gen_plan.json`（每张图宽高建议、参考图、保存文件名）。提示词原文照传，不要缩写。
3. **逐张生图**（豆包电脑版内置生图，`model_version=seedream_5.5`，宽高取 `gen_plan.json` 的建议值）：顺序固定 **图0 → 图1 → 图2 → 图3 → 图4 → 图5**。图0 纯文生图；**图1–图5 的参考图都用图0 返回的图片 URL**。每张生成后下载到 `<run_dir>/`，文件名严格用 `gen_plan.json` 里的：`_img0.png` `_img1.png` `_img2_gridA.png` `_img3_gridB.png` `_img4_gridC.png` `_img5_tips.png`。
4. **本地后处理 + 验收**：`python scripts/pipeline.py build --char <char.json> --out-dir <run_dir>`。脚本依次：图0 量化自检 → 图1 双规则绿幕抠图（bbox 裁切居中）→ 三张宫格切 24 个 GIF（帧差自检 + 自动降色数 ≤60KB）→ 图5 拆成 `tip_guide.jpg` / `tip_thanks.jpg` → `_suite24_overview.png` / `index.html` → `上传填写内容.txt` → `<char_id>_上传包.zip` → `验收报告.txt`（12 项 PASS/FAIL）。只查不改用 `verify`。
5. **目检（不能省）**：看 `_suite24_overview.png` 核对 24 个配字；把每个 GIF 的 3 帧拼一行看动作是否在动、第 3 帧≠第 1 帧；逐格看配饰（帽子/眼镜/铃铛…）是否都在；`cover.png` / `icon.png` 叠深色棋盘格看有无绿边白边；看 `banners/` 与两张 `tip_*.jpg` 文字是否完整。**出错只改 `char.json` 对应帧描述、只重生成出错的那一张宫格**，然后重跑 `build`；不要用图片编辑通道修文字。
6. **交付**：`index.html`（整套动图预览）、`<char_id>_上传包.zip`、`上传填写内容.txt`、`_suite24_overview.png`、`验收报告.txt`，并说明 12/12 验收结论与各文件用途。

## 硬约束
- 一套 = 6 张图（约 6 张豆包每日免费生图额度），重生成一张宫格 +1 张；不调用付费 API。
- 1:1 只有 1536×1536，不要指望 2K/4K；宫格一律用 3:2 的 4 行 × 6 列。
- 宫格提示词里不写 `R1C1` / `S2` / `P3` 之类代号；写明「4 行 6 列共 24 格，不要画成 6×6」「每格保留全部配饰」。
- 验收报告 12 项必须全部 PASS 才算完成。

详细规格与实测数据见 `references/`；许可 MIT（`LICENSE`）。