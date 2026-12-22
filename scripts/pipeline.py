# -*- coding: utf-8 -*-
"""doubao-emojigo（表情工坊）· 微信动态表情包流水线（默认豆包电脑版内置生图 Seedream 5.5）

每套 24 个动态表情 = 6 张图（默认由豆包电脑版内置生图 Seedream 5.5 生成；
其他宿主可换用任何能出图并支持参考图的生图模型，本脚本不绑定模型、不调 API）：
  图0  单张干净半身定妆照        1:1  → 全套唯一形象基准（纯白底、无文字、无分格、无道具）
  图1  2×2 定妆照                 1:1  → cover.png(240) / icon.png(50) / banners/(12×750×400)
  图2  表情 01–08  宫格 4行×6列   3:2  → gif/01..08.gif（每行 2 个表情，每个 3 帧）
  图3  表情 09–16  宫格 4行×6列   3:2  → gif/09..16.gif
  图4  表情 17–24  宫格 4行×6列   3:2  → gif/17..24.gif
  图5  2:1 赞赏合图               2:1  → tip_guide.jpg(750×560) / tip_thanks.jpg(750×750)

依赖只有 Python 3 + Pillow + numpy（不需要 Node.js）。
子命令：
  check    检查本机 Python / Pillow / numpy 是否就绪
  topics   查看默认选题池（assets/topic_pool.json，时令节日优先 + 类别轮换）/ --use <id> 标记已用
  prompts  输出 6 份生图提示词 + gen_plan.json（每张图的宽高建议、参考图、保存文件名）
  build    读取 _img0.._img5 原图 → 本地后处理 → 上传填写内容.txt → 总览页 → zip → 验收报告
  verify   只跑验收检查

用法（--out-dir 省略时默认存到 ./emoji-output/<char_id>/）:
  python scripts/pipeline.py check
  python scripts/pipeline.py prompts --char examples/chars/new-years-eve.json --out-dir runs/new-years-eve
  python scripts/pipeline.py build   --char examples/chars/new-years-eve.json --out-dir runs/new-years-eve
  python scripts/pipeline.py verify  --out-dir runs/new-years-eve
"""
import argparse
import base64
import json
import re
import sys
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path

# Pillow / numpy 延迟容错：缺依赖时 `check` 仍能运行并给出安装提示
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    _DEPS_OK = True
    _DEPS_ERR = ""
except Exception as _exc:  # noqa: BLE001
    _DEPS_OK = False
    _DEPS_ERR = repr(_exc)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
POOL_PATH = ROOT / "assets" / "topic_pool.json"

# ═══ 常量 ═══
SCREEN_DEFS = {
    "blue": {"label": "BLUE", "hex": "#0000FF", "rgb": (0, 0, 255)},
    "green": {"label": "GREEN", "hex": "#00FF00", "rgb": (0, 255, 0)},
}

DEFAULT_TIPS = {
    "guide_text": "赏个小心心吧",
    "thanks_text": "谢谢老板",
    "guide_scene": "角色正面半身，双手捧一个红色小打赏箱，大眼睛亮晶晶望着画面外，神情期待又有点不好意思，周围点缀几颗小星星。",
    "thanks_scene": "同一个角色深深向前鞠躬道谢，眼睛弯成两颗爱心，四周飘粉色爱心、金色星星和彩色纸屑，暖金色节日氛围。",
}

# 生图顺序：step → 文件名 / 比例 / 建议宽高（豆包电脑版内置生图实测：1:1=1536²、3:2≈1881×1254、2:1≈2×1.5K）
RAW_FILES = {
    0: "_img0.png",
    1: "_img1.png",
    2: "_img2_gridA.png",
    3: "_img3_gridB.png",
    4: "_img4_gridC.png",
    5: "_img5_tips.png",
}
STEP_SPECS = [
    {"step": 0, "file": "_img0.png", "prompt": "prompt_0_img0.txt", "aspect": "1:1", "w": 1536, "h": 1536, "ref": None,
     "note": "图0 干净形象基准：纯文生图，不带参考图"},
    {"step": 1, "file": "_img1.png", "prompt": "prompt_1_img1.txt", "aspect": "1:1", "w": 1536, "h": 1536, "ref": "_img0.png",
     "note": "图1 2×2 定妆照：带上图0 的 URL 做参考图（只锁形象）"},
    {"step": 2, "file": "_img2_gridA.png", "prompt": "prompt_2_gridA.txt", "aspect": "3:2", "w": 1872, "h": 1248, "ref": "_img0.png",
     "note": "图2 表情 01–08 宫格（4 行×6 列），参考图=图0"},
    {"step": 3, "file": "_img3_gridB.png", "prompt": "prompt_3_gridB.txt", "aspect": "3:2", "w": 1872, "h": 1248, "ref": "_img0.png",
     "note": "图3 表情 09–16 宫格（4 行×6 列），参考图=图0"},
    {"step": 4, "file": "_img4_gridC.png", "prompt": "prompt_4_gridC.txt", "aspect": "3:2", "w": 1872, "h": 1248, "ref": "_img0.png",
     "note": "图4 表情 17–24 宫格（4 行×6 列），参考图=图0"},
    {"step": 5, "file": "_img5_tips.png", "prompt": "prompt_5_tips.txt", "aspect": "2:1", "w": 1872, "h": 936, "ref": "_img0.png",
     "note": "图5 2:1 赞赏合图（左引导 / 右致谢），参考图=图0"},
]

# 24 组专属装饰（每套第 2 帧 / 第 3 帧各一条，24 格互不重复）
DECOS = [
    "下方两道短速度线", "右侧一个小对勾", "两侧各一个小音符", "右上方一个小问号",
    "右下角一点笔尖星", "右侧两个小对勾", "下方一道短横线", "下方一道短重线",
    "左右各一小朵云纹", "两侧短放射线", "右上方一个小问号", "四周四颗小星星",
    "下方两道短波浪线", "下方三道短横线", "两侧各一小片纸屑", "两侧短放射线",
    "右上方一个空心小方块", "右侧一道粉笔短线", "两侧各一个小音符", "右上方一枚小圆点",
    "下方一道短横线", "下方两道短波浪线", "左右各一小朵云纹", "两侧短感叹线",
]
TAILS = [
    "右上方一枚小圆点", "下方两道渐短横线", "左上方一个小三角", "右下方一道短弧线",
    "左下方一枚小菱形", "右上方一个小勾", "下方一道短竖线", "左上方两枚小圆点",
    "右下方一小朵云纹", "右上方一道短斜线", "左下方一个小空心圈", "右上方一枚小四角星",
    "右上方一枚小三角", "下方两道渐短横线", "右下方一片小纸屑", "左上方一枚小圆点",
    "左下方一个小空心圈", "右下方一道短斜线", "右上方一个小音符", "右上方一个小勾",
    "下方一道短竖线", "左上方一枚小菱形", "右下方一小朵云纹", "右上方一道短弧线",
]


# ═══ 配置校验（0 次生图前的护栏）═══
_CLEAN_ACTION = re.compile(
    r"推一只|推着|举着|举起|举一|举一把|握着|握一|拿着|手拿|手持|抱着|抱一|"
    r"捧着|捧一|端着|端一|夹着|腋下夹|扛着|扛一|托着|手托|按计算|爪子按|"
    r"面前|身后|探出|拎着|拖着|拨着|翻着"
)
_CLEAN_PROP = re.compile(
    r"购物车|计算器|纸箱|票据|课本|粉笔|卷子|打赏箱|扫码枪|方向盘|剪刀|口镜|"
    r"奶缸|木勺|补光灯|小旗|单据|托盘|卷宗|相机包|哑铃|哨子|甲油瓶|对讲机|"
    r"登记本|小毛巾|卷尺|滚筒刷|红苹果|橘子|香蕉|钱包|优惠券|账单|退货单|"
    r"硬币|小样品|购物袋|手机|小屏|商品"
)
_CLEAN_GREEN_OK = re.compile(r"不含任何绿色|无任何绿色|不含绿色|全身无绿色")
_TEXT_OK = re.compile(r"^[\u4e00-\u9fff]{1,4}$")


def check_clean_desc(clean):
    """char_desc_clean 必须是纯外观（物种/五官/发型/配饰/服饰/画风），不含动作或手持道具。"""
    issues = []
    if not clean or not clean.strip():
        return ["char_desc_clean 为空"]
    a = _CLEAN_ACTION.findall(clean)
    p = _CLEAN_PROP.findall(clean)
    if a:
        issues.append("含动作词：" + "、".join(dict.fromkeys(a)))
    if p:
        issues.append("含手持道具词：" + "、".join(dict.fromkeys(p)))
    if not _CLEAN_GREEN_OK.search(clean):
        issues.append("缺『不含任何绿色』绿色约束")
    return issues


def validate_char(char):
    errs = []
    for k in ("name", "char_id", "char_desc_clean"):
        if not char.get(k):
            errs.append(f"缺字段 {k}")
    if char.get("char_desc_clean"):
        errs += [f"char_desc_clean {x}" for x in check_clean_desc(char["char_desc_clean"])]
    exprs = char.get("expressions") or []
    if len(exprs) != 24:
        errs.append(f"expressions 需要 24 个，当前 {len(exprs)} 个")
    seen = set()
    for i, e in enumerate(exprs, 1):
        t = (e.get("text") or "").strip()
        if not _TEXT_OK.match(t):
            errs.append(f"第 {i} 个表情文字「{t}」须为 1–4 个汉字（无空格/标点/字母/数字）")
        if t in seen:
            errs.append(f"表情文字重复：「{t}」")
        seen.add(t)
        parts = [x.strip() for x in (e.get("frames") or "").split("→") if x.strip()]
        if len(parts) < 3:
            errs.append(f"第 {i} 个表情「{t}」frames 至少 3 段（用 → 分隔），当前 {len(parts)} 段")
        if e.get("text_motion", "rise_zoom") not in ("rise_zoom", "swing_sink", "pop"):
            errs.append(f"第 {i} 个表情 text_motion 只能是 rise_zoom / swing_sink / pop")
    return errs


# ═══ 提示词 ═══
def three_frames(e):
    p = [x.strip() for x in e["frames"].split("→")]
    p += ["回落到起始姿态"] * max(0, 4 - len(p))
    return [p[0], p[2], p[3]]


def _motion_phrase(motion, k):
    """k=1/2/3，返回该帧的文字动效描述（可空串）。"""
    if motion == "swing_sink":
        return {1: "", 2: "文字放大到约110%并明显下沉", 3: "文字缩到约92%并轻微左倾"}[k]
    if motion == "pop":
        return {1: "文字略小、位置略偏上", 2: "文字放大到约125%", 3: "文字落到约95%并轻微右倾"}[k]
    return {1: "", 2: "文字放大到约120%并上浮", 3: "文字缩到约90%并轻微右倾"}[k]


def build_img0_prompt(desc):
    """desc 必须是「纯外观」描述（char_desc_clean）：不含动作/道具/场景。"""
    return f"""请输出一张 1:1 正方形的**单张角色形象定妆照**，画面里只有一个角色，不是分格图、不是拼图。

【角色 · 必须画准】这是本套表情包唯一的主角，请严格按下面这句设定的物种、毛色或肤色、脸型与五官、发型、眼镜与其它配饰、服装款式与配色来画，不得自行改变、增减或替换任何一项外观特征，也不得画成别的角色：
{desc}
统一为粗黑描边、2D 扁平矢量插画、表情包画风。正面微侧、腰部以上半身，五官完整清晰；角色居中，头顶与左右留出均匀空白，头部约占画面高度的三分之一；双手自然放在身前或垂下，双手空着、不拿任何东西。

【背景】整张图是**纯白（#FFFFFF）均匀单色背景**，无渐变、无阴影、无纹理、无光斑、无地面线、无投影。

【严禁 · 本图只画角色本身，不画任何道具】
- 任何文字 / 汉字 / 数字 / 字母 / 水印 / 签名 / 编号；
- 分格、网格线、边框、外框、第二个角色、其它动物或人物；
- 任何道具或手持物：不论上面的角色设定里是否提到，购物车、手机、计算器、纸箱、钱包、优惠券、商品、包装、课本、书本、黑板、卷子、打赏箱、工具、电子设备、桌椅、植物、建筑一律不画；设定里若出现动作或道具描述，只取其中的外观信息，动作与道具全部忽略；
- 绿色、绿幕、纯绿背景或任何绿色元素；
- 全身站姿、腿脚、裤子、鞋子；透明背景、抠像色块、艺术字、装饰符号、速度线、星星；
- 画面裁切到头顶或手臂。

这张图是全套表情包唯一的形象基准：越干净、越标准、越像一个可复用的角色设定图越好。"""


REF_GRID64 = """
【参考图 · 只锁形象】传入的参考图是「本套主角」的一张干净正面半身形象图：纯白单色背景、无文字、无分格、无道具。本图 24 格必须严格复用参考图里那个角色的物种、毛色或肤色深浅、脸型与五官、口鼻浅色区、发型、眼镜或其它配饰的有无与形状、服装款式与配色、腮红、描边粗细、整体画风，必须看起来是同一个人、同一位画师画的。严禁改变其中任何一项：不得换物种、换毛色、换脸型、换发型、增减配饰、换衣服配色、换描边粗细；参考图里没有的配饰不要凭空添加。
参考图只用于锁定角色外观：严禁复制它的构图、姿态或任何文字（它本来就没有文字）。本图仍是严格 4 行 × 6 列宫格，每格纯白背景、腰部以上半身、只有一行指定中文大字；每格的动作与小道具严格只按下面逐格清单执行，各格互不串用，不要给所有格子都画上同一件道具。
"""


def build_grid_prompt(exprs8, desc, ref=True):
    """4 行 × 6 列 = 24 格 = 8 个表情 × 3 帧。每行：左 3 格=一个表情，右 3 格=下一个表情。"""
    lines = []
    for row in range(4):
        cells = []
        for half in range(2):
            idx = row * 2 + half
            e = exprs8[idx]
            fr = three_frames(e)
            motion = e.get("text_motion", "rise_zoom")
            deco = DECOS[idx % 24]
            tail = TAILS[idx % 24]
            for k in range(3):
                col = half * 3 + k + 1
                bits = [f"帧{k + 1} {fr[k]}"]
                mp = _motion_phrase(motion, k + 1)
                if k == 1:
                    bits.append(f"{mp}，{deco}" if mp else deco)
                elif k == 2:
                    bits.append(f"{mp}，{tail}" if mp else tail)
                elif mp:
                    bits.append(mp)
                cells.append(f"C{col}「{e['text']}」" + "，".join(bits))
        lines.append(f"第{row + 1}行：" + "｜".join(cells))
    table = "\n".join(lines)
    ref_block = REF_GRID64 if ref else ""

    return f"""请输出一张 3:2 横版大图，严格等分成 4 行 × 6 列 = 24 个等大正方形格子（是 4 行 6 列、共 24 格，绝不要画成 6 行 6 列 36 格）。

【布局 · 最高优先级】
- 4 行 6 列 = 24 格，不多不少，严格对齐、等宽等高；格间只有很窄的纯白间隙
- 每格是独立完整小画面：纯白背景 + 同一角色腰部以上半身 + 顶部一行中文大字
- 24 格构图完全一致（角色大小、位置、取景、镜头相同）
- 配字占格高约 1/5，深棕黑粗体、白描边、清晰可读；字体样式统一，但字号/上下位置/倾斜/四周小装饰按清单逐帧变化

【角色 · 24 格同一个人】
{desc}
每一格都必须保留角色设定里的全部配饰（帽子、眼镜、铃铛等），即使闭眼、眯眼或眼睛很小也要保留，不许省略。
逐格清单里写明的动作与动作小道具（如清单、日历、红包、杯子等）按该格描述画；清单没写到的道具不要画。
五官、配饰（有无与样式均保持一致）、发型、服装款式与配色、描边粗细、画风 24 格完全一致，不得重新设计，也不得凭空添加设定里没有的配饰。
{ref_block}
【配字硬要求】
- 每格有且只有一行中文大字，内容＝该格「」内的文字；汉字必须完全正确
- 同一表情 3 帧文字一字不差、字形标准不变
- 动效只允许：字号缩放、上下位移、轻微倾斜、四周空白处的小图形装饰
- 动效以字号位移为主：3 帧之间字高或位置必须肉眼可见不同，完全相同即不合格
- 装饰只能是极小的纯图形（线条/星点/对勾/音符/云纹），只放在文字四周空白处，严禁遮挡、挤压、穿过任何笔画
- 严禁统一的大黄色五角星，星星只允许很小的点缀

【禁止清单】错字、缺笔画、乱码、拼音、外文、数字、字母、编号、格号、多余文字、艺术字、变形字、重影、裂痕、空心字、格线、外框、标记文字、腿脚、全身、第二只角色、绿色、背景道具、参考图里的旧文字

【动效规则】
- 写「文字放大到约120%并上浮」的帧：把该格文字放大、位置比第 1 帧略高
- 写「文字放大到约110%并明显下沉」的帧：文字放大一些、位置明显压低
- 写「文字略小、位置略偏上」的帧：文字比其它格略小、略靠上
- 写「文字缩到约90%/92%/95%并轻微左倾/右倾」的帧：文字缩一圈并轻微歪斜

【逐格清单】每行 6 格：左 3 格 C1–C3 是一个表情的 3 帧（起始→高潮→回弹），右 3 格 C4–C6 是下一个表情的 3 帧。同一表情 3 帧的角色动作要有可见变化，五官、衣服、配色与构图不变，第 3 帧不得复制第 1 帧；不同表情动作与装饰明显不同。
{table}"""


def build_image1_prompt(desc, screen):
    sc = SCREEN_DEFS.get(screen, SCREEN_DEFS["green"])
    return (
        f"Four equal square panels arranged 2×2 on white background. NO grid lines, NO borders between panels — just clean white space separating them. All 4 panels feature the SAME {desc}, looking identical across every panel.\n\n"
        f"PANEL 1 (TOP-LEFT) — FULL BODY COVER: The character standing, full body centered. Solid {sc['label']} background ({sc['hex']}). No text.\n\n"
        f"PANEL 2 (TOP-RIGHT) — HEAD CLOSEUP ICON: Extreme closeup of the face. Solid {sc['label']} background ({sc['hex']}). No text.\n\n"
        "PANEL 3 (BOTTOM-LEFT) — BANNER SCENE 1: Richly detailed indoor scene appropriate to this character's identity, filling ENTIRE panel. Character centered, no solid background. No text.\n\n"
        "PANEL 4 (BOTTOM-RIGHT) — BANNER SCENE 2: Richly detailed outdoor scene appropriate to this character's identity, filling ENTIRE panel. Character centered, vibrant colors, no solid background. No text.\n\n"
        "CRITICAL: IDENTICAL character in all 4 panels. Strict 2×2 equal grid, no dividing lines, square 1:1."
    )


REF_IMG1 = """
REFERENCE IMAGE (appearance lock): It shows THIS set's main character as one clean upper-body portrait on plain pure white background. Reuse EXACTLY its species, fur or skin tone, face shape and features, muzzle or light facial patch, hairstyle, glasses or any other accessory (including whether it has one at all), clothing style and colors, blush, outline weight and overall drawing style in ALL 4 panels, so all four look like the SAME character by the SAME artist. Do NOT change any of these, do NOT swap the species, and do NOT add accessories the reference does not have. ONLY the appearance is borrowed: the white background is NOT part of the character - PANEL 1 and PANEL 2 MUST still use the specified solid GREEN chroma-key background, PANEL 3 and PANEL 4 still full detailed scenes appropriate to this character's identity. Do NOT copy the reference framing, pose, or any text. The reference shows upper body only; complete the lower body naturally in PANEL 1 in the same style. No text, no grid, no extra characters anywhere.
"""


REF_TIPS = """
【参考图 · 只锁形象】传入的参考图是「本套主角」的一张干净正面半身形象图（纯白单色背景、无文字、无分格、无道具）。本图左右两格必须严格复用参考图里那个角色的物种、毛色或肤色深浅、脸型与五官、发型、眼镜或其它配饰的有无与形状、服装款式与配色、描边粗细与整体画风，两格必须是同一个人、同一位画师；严禁改变其中任何一项，也严禁画成别的角色。只借外观，严禁复制参考图的构图、姿态或任何文字；本图仍是左右两格、纯白背景、半身构图。
"""


def build_tips_prompt(desc, tips, ref=True):
    return f"""生成一张 2:1 横幅图，画面平均分成左右两个正方形方格，左右各占整图宽度一半、高度相同；两格之间没有分隔线、没有边框、没有空隙、没有编号、没有水印。

【角色】{desc} 两格必须是完全同一个角色、同一位画师画风。配色不含任何绿色。

【左格 · 赞赏引导图】{tips['guide_scene']} 画面上方一个圆角对话气泡里写着粗体中文「{tips['guide_text']}」。

【右格 · 赞赏致谢图】{tips['thanks_scene']} 画面上方一个圆角对话气泡里写着粗体中文「{tips['thanks_text']}」。

【裁切安全区 · 最高优先级】左格上下各留约 15% 高度的纯背景空白，对话气泡、中文文字、角色、道具以及所有装饰都必须完整落在左格中间 70% 高度的横向安全带内；气泡上沿不得低于左格顶部 15% 线，角色与道具底部不得高于左格底部 15% 线。右格按正方形满幅构图，主体居中即可。

【统一】两格都是纯白背景且颜色一致；不要网格线、不要分格框、不要数字编号、不要英文、不要额外文字、不要水印、不要第二个角色、不要出现腿脚或全身站姿。
{REF_TIPS if ref else ""}
"""


def gen_plan():
    return STEP_SPECS


def prompt_for_step(step, char, exprs, tips):
    desc_grid = char["char_desc_clean"].replace("角色全身不含任何绿色", "角色配色不含任何绿色")
    if step == 0:
        return build_img0_prompt(char["char_desc_clean"])
    if step == 1:
        return build_image1_prompt(char["char_desc_clean"], char.get("screen", "green")) + REF_IMG1
    if step in (2, 3, 4):
        idx = step - 2
        exprs8 = exprs[idx * 8:(idx + 1) * 8]
        return build_grid_prompt(exprs8, desc_grid, ref=True)
    if step == 5:
        return build_tips_prompt(desc_grid, tips, ref=True)
    raise ValueError(step)


# ═══ 图0 本地量化自检 ═══
def check_img0(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if not (0.95 <= w / h <= 1.05):
        return False, f"非正方形 {w}×{h}（图0 必须是 1:1）"
    a = np.asarray(im, dtype=int)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    green = float(((g > 110) & (g > r * 1.30) & (g > b * 1.30)).mean())
    if green > 0.002:
        return False, f"绿色像素占比 {green:.5f}（疑似绿幕污染，>0.002）"
    k = min(80, w // 10, h // 10)
    corner = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
                             a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)])
    std = float(corner.std(axis=0).mean())
    if std > 12:
        return False, f"四角背景不均匀 std={std:.1f}（疑似渐变/场景，>12）"
    return True, f"{w}×{h} / 绿色 {green:.6f} / 四角背景 std {std:.1f}"


# ═══ 图1 后处理（色距法抠图）→ cover.png / icon.png / banners/ ═══
def postprocess_image1(img1, out_dir, screen):
    sr, sg, sb = SCREEN_DEFS.get(screen, SCREEN_DEFS["green"])["rgb"]
    w, h = img1.size
    hw, hh = w // 2, h // 2
    inset = 10

    def chroma_remove(im, square_size, pad_ratio=0.04):
        arr = np.array(im.convert("RGBA")).astype(int)
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        # 规则1：到绿幕参考色的距离
        d = np.sqrt((r - sr) ** 2 + (g - sg) ** 2 + (b - sb) ** 2)
        a1 = np.where(d < 90, 0.0, np.where(d > 200, 1.0, (d - 90) / 110))
        # 规则2：绿色溢出（g 明显高于 r、b 的浅绿边/抗锯齿残边）。角色本身不含绿色，可放心去。
        excess = g - np.maximum(r, b)
        a2 = np.clip((18 - excess) / 10.0, 0.0, 1.0)
        arr[:, :, 3] = (np.minimum(a1, a2) * 255).astype(np.uint8)
        rgba = Image.fromarray(arr.astype(np.uint8), "RGBA")
        # 按主体包围盒裁切 → 居中放进透明方形画布（去掉白边 / 绿边 / 留白不均）
        ys, xs = np.where(arr[:, :, 3] > 40)
        if len(xs) == 0:
            return rgba.resize((square_size, square_size), Image.LANCZOS)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        crop = rgba.crop((x0, y0, x1, y1))
        cw, ch = crop.size
        inner = int(square_size / (1 + 2 * pad_ratio))
        s = inner / max(cw, ch)
        nw, nh = max(1, round(cw * s)), max(1, round(ch * s))
        crop = crop.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGBA", (square_size, square_size), (0, 0, 0, 0))
        canvas.paste(crop, ((square_size - nw) // 2, (square_size - nh) // 2), crop)
        return canvas

    chroma_remove(img1.crop((inset, inset, hw - inset, hh - inset)), 240) \
        .save(out_dir / "cover.png", "PNG", optimize=True)
    chroma_remove(img1.crop((hw + inset, inset, w - inset, hh - inset)), 50, pad_ratio=0.0) \
        .save(out_dir / "icon.png", "PNG", optimize=True)

    banner_dir = out_dir / "banners"
    banner_dir.mkdir(exist_ok=True)
    for old in banner_dir.glob("*.jpg"):
        old.unlink()
    for bname, bx in [("banner1", 0), ("banner2", hw)]:
        cell = img1.crop((bx + inset, hh, bx + hw - inset, h)).convert("RGB")
        cw, chh = cell.size
        crop_h = int(cw * 8 / 15)
        slack = max(1, chh - crop_h)
        # 6 个裁切位置落在 12%~88% 之间，尽量让角色脸部完整留在横幅里
        offsets = [round(slack * (0.12 + 0.152 * i)) for i in range(6)]
        for offset in offsets:
            bc = cell.crop((0, offset, cw, min(offset + crop_h, chh)))
            bp = banner_dir / f"{bname}_top{offset}.jpg"
            bc.resize((750, 400), Image.LANCZOS).save(bp, "JPEG", quality=88, optimize=True)
    print("  cover.png / icon.png / banners/ (12张) 已生成")


# ═══ 4×6 宫格切片 → 8 个 3 帧 GIF ═══
def save_gif(frames, colors, path, dur):
    base = frames[0].convert("P", palette=Image.ADAPTIVE, colors=colors)
    q = [base] + [f.quantize(palette=base, dither=Image.Dither.NONE) for f in frames[1:]]
    for qi in q:
        qi.info.pop("transparency", None)
    q[0].save(path, save_all=True, append_images=q[1:],
              duration=dur, loop=0, disposal=2, optimize=True)
    return path.stat().st_size / 1024


def slice_grid(img, exprs8, gif_dir, offset, dur, inset=12):
    W, H = img.size
    cols, rows = 6, 4
    bx = [round(i * W / cols) for i in range(cols + 1)]
    by = [round(i * H / rows) for i in range(rows + 1)]
    cell_w = min(bx[i + 1] - bx[i] for i in range(cols)) - 2 * inset
    cell_h = min(by[i + 1] - by[i] for i in range(rows)) - 2 * inset
    print(f"  宫格原图 {W}×{H}，每格裁后 {cell_w}×{cell_h} → 240（{'下采样' if min(cell_w, cell_h) >= 240 else '⚠ 需放大'}）")

    def cell(r, c):
        f = img.crop((bx[c] + inset, by[r] + inset, bx[c + 1] - inset, by[r + 1] - inset))
        w, h = f.size
        s = min(w, h)
        f = f.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
        return f.resize((240, 240), Image.LANCZOS)

    cells = [[cell(r, c) for c in range(cols)] for r in range(rows)]
    firsts, ok = [], True
    for k in range(8):
        r, start = k // 2, (k % 2) * 3
        frames = cells[r][start:start + 3]
        p = gif_dir / f"{offset + k + 1:02d}.gif"
        colors = 64
        for c in (64, 48, 32, 24, 16, 12):
            if save_gif(frames, c, p, dur) <= 60:
                colors = c
                break
        else:
            colors = 12
        kb = p.stat().st_size / 1024
        arrs = [np.asarray(f, dtype=float) for f in frames]
        d1 = float(np.abs(arrs[0] - arrs[1]).mean())
        d2 = float(np.abs(arrs[1] - arrs[2]).mean())
        good = kb <= 60 and d1 > 3 and d2 > 3
        ok &= good
        firsts.append(frames[0])
        print(f"  {p.name} [{exprs8[k]['text']}] {colors}色 {kb:.1f}KB "
              f"帧差 {d1:.0f}/{d2:.0f} {'OK' if good else '⚠'}")
    return firsts, ok


# ═══ 2:1 赞赏合图 → tip_guide.jpg / tip_thanks.jpg ═══
def split_tips(img, out_dir):
    W, H = img.size
    half = W // 2
    left = img.crop((0, 0, half, H))
    right = img.crop((half, 0, W, H))

    arr = np.asarray(left)
    patches = np.concatenate([arr[:20, :20].reshape(-1, 3), arr[:20, -20:].reshape(-1, 3),
                              arr[-20:, :20].reshape(-1, 3), arr[-20:, -20:].reshape(-1, 3)])
    bg = tuple(int(x) for x in np.median(patches, axis=0))
    base = left.resize((560, 560), Image.LANCZOS)
    guide = Image.new("RGB", (750, 560), bg)
    guide.paste(base, ((750 - 560) // 2, 0))
    thanks = right.resize((750, 750), Image.LANCZOS)

    gp, tp = out_dir / "tip_guide.jpg", out_dir / "tip_thanks.jpg"
    guide.save(gp, "JPEG", quality=90, optimize=True)
    thanks.save(tp, "JPEG", quality=90, optimize=True)
    print(f"  tip_guide.jpg 750×560 {gp.stat().st_size / 1024:.0f}KB / "
          f"tip_thanks.jpg 750×750 {tp.stat().st_size / 1024:.0f}KB (背景取样 {bg})")
    return guide, thanks


# ═══ 整套总览 + 动画预览页（纯本地）═══
def make_overview(gif_dir, exprs24, out_dir, name=""):
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 17)
    except OSError:
        try:
            font = ImageFont.truetype("/System/Library/Fonts/PingFang.ttc", 17)
        except OSError:
            font = ImageFont.load_default()
    firsts = []
    for i in range(24):
        im = Image.open(gif_dir / f"{i + 1:02d}.gif")
        im.seek(0)
        firsts.append(im.convert("RGB"))
    cw, cols = 240, 4
    ov = Image.new("RGB", (cw * cols, (cw + 26) * 6), (250, 250, 250))
    d = ImageDraw.Draw(ov)
    for i, f in enumerate(firsts):
        x, y = (i % cols) * cw, (i // cols) * (cw + 26)
        ov.paste(f, (x, y + 26))
        d.text((x + 6, y + 4), f"{i + 1:02d} {exprs24[i]['text']}", fill=(20, 20, 20), font=font)
    ov.save(out_dir / "_suite24_overview.png")

    cards = "\n".join(
        f'<div class="card"><div class="hd"><span class="no">{i + 1:02d}</span>'
        f'<span class="txt">{exprs24[i]["text"]}</span></div>'
        f'<img src="data:image/gif;base64,'
        f'{base64.b64encode((gif_dir / f"{i + 1:02d}.gif").read_bytes()).decode()}" '
        f'width="240" height="240"></div>' for i in range(24))
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{name} · 24 个表情 GIF 整套预览</title><style>
*{{box-sizing:border-box}}body{{margin:0;padding:28px;background:#f6f4ef;color:#2b2620;
font-family:"Microsoft YaHei",sans-serif}}h1{{font-size:22px;margin:0 0 16px}}
.grid{{display:grid;grid-template-columns:repeat(4,252px);gap:16px}}
.card{{background:#fff;border:1px solid #e5ded2;border-radius:10px;padding:8px}}
.hd{{display:flex;gap:8px;padding:2px 4px 8px}}.no{{font-size:12px;color:#9a8c7a;font-weight:700}}
.txt{{font-size:16px;font-weight:700}}img{{display:block;width:240px;height:240px;border-radius:6px}}
</style></head><body><h1>{name} · 24 个表情 GIF 整套预览（240×240 / 3帧 / 纯白底）</h1>
<div class="grid">{cards}</div></body></html>"""
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print("  _suite24_overview.png / index.html 已生成")


# ═══ 上传填写内容.txt ═══
def write_upload_text(char, exprs, tips, out_dir):
    up = char.get("upload") or {}
    title = up.get("title") or f"{char['name']}日常"
    alts = up.get("title_alt") or []
    desc = up.get("desc") or f"{char['name']}的 24 个日常动态表情。"
    desc_alt = up.get("desc_alt") or []
    kws = up.get("keywords") or [char["name"]]
    cat = up.get("category") or "日常"
    copyright_ = up.get("copyright") or "原创"

    L = []
    L.append(f"╔══════════════════════════════════════════════════════════════╗")
    L.append(f"║  {title} — 上传填写内容（{char['char_id']}）")
    L.append(f"║  24 个动态表情 · 6 张生图（图0~图5）· Seedream 5.5 / 豆包电脑版")
    L.append(f"╚══════════════════════════════════════════════════════════════╝")
    L.append("")
    L.append("【一、专辑信息】")
    L.append(f"表情包名称（主推）：{title}")
    for i, a in enumerate(alts, 1):
        L.append(f"表情包名称（备选{i}）：{a}")
    L.append(f"表情介绍（主推）：{desc}")
    for i, a in enumerate(desc_alt, 1):
        L.append(f"表情介绍（备选{i}）：{a}")
    L.append(f"表情分类：{cat}")
    L.append(f"关键词：{'、'.join(kws)}")
    L.append(f"版权声明：{copyright_}")
    L.append("")
    L.append("【二、赞赏设置】")
    L.append(f"赞赏引导语：{tips['guide_text']}   （配图：tip_guide.jpg，750×560）")
    L.append(f"赞赏感谢语：{tips['thanks_text']}   （配图：tip_thanks.jpg，750×750）")
    L.append("")
    L.append("【三、24 条表情名称与含义】")
    L.append("（上传时按 01→24 的顺序逐条填；文件名与序号一一对应）")
    for i, e in enumerate(exprs, 1):
        usage = e.get("usage") or e.get("name") or e["text"]
        L.append(f"{i:02d}  {e['text']:<4}  ｜  {usage}")
    L.append("")
    L.append("【四、文件上传对照】")
    L.append("表情主图    gif/01.gif ~ gif/24.gif     240×240 GIF · 3 帧 · 200ms · 纯白底 · ≤60KB")
    L.append("表情封面图  cover.png                   240×240 透明底 PNG")
    L.append("表情图标    icon.png                    50×50 透明底 PNG")
    L.append("详情页横幅  banners/banner1_top*.jpg    6 张 750×400")
    L.append("聊天面板横幅 banners/banner2_top*.jpg   6 张 750×400（共 12 张，无文字）")
    L.append("赞赏引导图  tip_guide.jpg               750×560")
    L.append("赞赏致谢图  tip_thanks.jpg              750×750")
    L.append("")
    L.append("【五、提交前最后一眼】")
    L.append("□ 24 个 GIF 都在动（3 帧内容有明显变化），没有静止帧")
    L.append("□ 每张 GIF 的第一帧文字和表情都对，没有错字/缺笔画")
    L.append("□ GIF 背景是纯白（不是米白/灰白/带纹理）")
    L.append("□ cover.png / icon.png 背景已抠净，没有残留绿边")
    L.append("□ 12 张横幅都是 750×400，画面里没有文字")
    L.append("□ tip_guide.jpg / tip_thanks.jpg 文字完整、没被裁到")
    L.append("□ 表情名称与介绍没有品牌名、二维码、引流词")
    L.append("□ 24 条含义描述逐条核对过，没有和文字对不上的")
    L.append("")
    p = out_dir / "上传填写内容.txt"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"  {p.name} 已生成（{len(exprs)} 条表情文案）")
    return p


# ═══ zip 打包 ═══
def make_zip(out_dir, char_id):
    zpath = out_dir / f"{char_id}_上传包.zip"
    if zpath.exists():
        zpath.unlink()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in ["cover.png", "icon.png", "tip_guide.jpg", "tip_thanks.jpg", "上传填写内容.txt"]:
            p = out_dir / rel
            if p.exists():
                z.write(p, rel)
        for p in sorted((out_dir / "banners").glob("*.jpg")):
            z.write(p, f"banners/{p.name}")
        for p in sorted((out_dir / "gif").glob("*.gif")):
            z.write(p, f"gif/{p.name}")
    print(f"  {zpath.name} 已生成（{zpath.stat().st_size / 1024 / 1024:.1f}MB）")
    return zpath


# ═══ 验收检查 ═══
def verify_outputs(out_dir):
    rows = []

    def add(ok, item, msg):
        rows.append((bool(ok), item, msg))

    gif_dir = out_dir / "gif"
    gifs = sorted(gif_dir.glob("*.gif")) if gif_dir.exists() else []
    add(len(gifs) == 24, "GIF 数量", f"{len(gifs)}/24")
    bad, max_kb = [], 0.0
    for i in range(1, 25):
        p = gif_dir / f"{i:02d}.gif"
        if not p.exists():
            bad.append(f"{i:02d}缺失")
            continue
        im = Image.open(p)
        n = getattr(im, "n_frames", 1)
        kb = p.stat().st_size / 1024
        max_kb = max(max_kb, kb)
        if im.size != (240, 240) or n != 3 or kb > 60:
            bad.append(f"{i:02d} {im.size[0]}×{im.size[1]}/{n}帧/{kb:.1f}KB")
    add(not bad, "GIF 规格 240×240 · 3帧 · ≤60KB", "全部合格" if not bad else "不合格：" + "；".join(bad[:8]) + f"（最大 {max_kb:.1f}KB）")

    for fname, size, kb_warn in [("cover.png", (240, 240), 100), ("icon.png", (50, 50), 30)]:
        p = out_dir / fname
        if not p.exists():
            add(False, fname, "缺失")
            continue
        im = Image.open(p)
        a = np.asarray(im.convert("RGBA"))[:, :, 3]
        trans = float((a < 16).mean())
        kb = p.stat().st_size / 1024
        ok = im.size == size and im.mode == "RGBA" and trans > 0.03
        add(ok, fname, f"{im.size[0]}×{im.size[1]} {im.mode} 透明占比 {trans * 100:.0f}% {kb:.1f}KB"
            + ("（偏大）" if kb > kb_warn else ""))

    bd = out_dir / "banners"
    bl = sorted(bd.glob("*.jpg")) if bd.exists() else []
    bbad, bmax = [], 0.0
    for p in bl:
        im = Image.open(p)
        kb = p.stat().st_size / 1024
        bmax = max(bmax, kb)
        if im.size != (750, 400):
            bbad.append(f"{p.name} {im.size}")
    add(len(bl) == 12 and not bbad, "banners 12 张 750×400", f"{len(bl)} 张，最大 {bmax:.0f}KB" + ("；" + "；".join(bbad) if bbad else ""))

    for fname, size in [("tip_guide.jpg", (750, 560)), ("tip_thanks.jpg", (750, 750))]:
        p = out_dir / fname
        if not p.exists():
            add(False, fname, "缺失")
            continue
        im = Image.open(p)
        add(im.size == size, fname, f"{im.size[0]}×{im.size[1]} {p.stat().st_size / 1024:.0f}KB")

    ov = out_dir / "_suite24_overview.png"
    add(ov.exists(), "_suite24_overview.png", "存在" if ov.exists() else "缺失")

    idx = out_dir / "index.html"
    if idx.exists():
        n = idx.read_text(encoding="utf-8").count("data:image/gif;base64,")
        add(n == 24, "index.html 内嵌 24 个 GIF", f"内嵌 {n} 个")
    else:
        add(False, "index.html", "缺失")

    add((out_dir / "上传填写内容.txt").exists(), "上传填写内容.txt", "存在" if (out_dir / "上传填写内容.txt").exists() else "缺失")

    raws = [RAW_FILES[i] for i in range(6) if (out_dir / RAW_FILES[i]).exists()]
    add(len(raws) == 6, "6 张生图原图 _img0~_img5", ", ".join(raws) if raws else "缺失")

    zips = list(out_dir.glob("*_上传包.zip"))
    add(bool(zips), "上传包 zip", zips[0].name if zips else "缺失")

    # 整体结论
    fails = [r for r in rows if not r[0]]
    lines = ["【doubao-emojigo 验收报告】", f"目录：{out_dir}", ""]
    for ok, item, msg in rows:
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {item} —— {msg}")
    lines.append("")
    lines.append(f"结论：{len(rows) - len(fails)}/{len(rows)} 项通过" + ("" if not fails else "；需处理：" + "、".join(x[1] for x in fails)))
    report = "\n".join(lines)
    (out_dir / "验收报告.txt").write_text(report, encoding="utf-8")
    print("\n" + report)
    return not fails


# ═══ CLI 命令 ═══
def load_char(path):
    char = json.loads(Path(path).read_text(encoding="utf-8"))
    errs = validate_char(char)
    if errs:
        print("char.json 校验不通过：")
        for e in errs:
            print("  -", e)
        sys.exit(2)
    return char


def resolve_out_dir(char, out_dir):
    """--out-dir 省略时，默认存到「当前目录/emoji-output/<char_id>/」"""
    if out_dir:
        return Path(out_dir).resolve()
    return (Path.cwd() / "emoji-output" / char["char_id"]).resolve()


def require_deps():
    if not _DEPS_OK:
        sys.exit(
            "ERROR: 缺少 Python 依赖（本流水线只需要 Python 3 + Pillow + numpy，不需要 Node.js）："
            + _DEPS_ERR
            + "\n请执行: python -m pip install pillow numpy\n装好后先跑: python scripts/pipeline.py check"
        )


def cmd_topics(args):
    """选题池：列出可用选题（时令节日优先 + 类别轮换），或 --use <id> 标记已用。"""
    if not POOL_PATH.exists():
        sys.exit(f"ERROR: 选题池不存在 {POOL_PATH}")
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    topics = pool.get("topics") or []
    if args.use:
        t = next((x for x in topics if x.get("id") == args.use), None)
        if not t:
            sys.exit(f"ERROR: 选题不存在：{args.use}")
        t["status"] = "used"
        t["used_at"] = (args.date or date.today().isoformat())
        POOL_PATH.write_text(json.dumps(pool, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"已标记已用：{t['id']} {t['title']}（{t['char_id']}） used_at={t['used_at']}")
        return

    today = date.fromisoformat(args.date) if args.date else date.today()
    md = today.strftime("%m-%d")

    def in_window(t):
        w = t.get("window")
        if not w or len(w) != 2:
            return False
        a, b = w
        return (a <= md <= b) if a <= b else (md >= a or md <= b)

    pending = [x for x in topics if x.get("status", "pending") == "pending"]
    if args.category:
        pending = [x for x in pending if x.get("category") == args.category]
    inwin = [x for x in pending if in_window(x)]
    rest = [x for x in pending if x not in inwin]
    rot = pool.get("category_rotation") or []
    used_cnt = Counter(x.get("category") for x in topics if x.get("status") == "used")

    def rank(t):
        c = t.get("category", "")
        return (used_cnt.get(c, 0), rot.index(c) if c in rot else len(rot), t.get("id", ""))

    rest.sort(key=rank)
    shown = inwin + rest
    if args.limit and args.limit > 0:
        shown = shown[: args.limit]
    if args.json:
        print(json.dumps(shown, ensure_ascii=False, indent=1))
        return
    cnt = Counter(x.get("category") for x in topics if x.get("status", "pending") == "pending")
    print(f"选题池（{today.isoformat()}）：共 {len(topics)} 条，待做 {sum(cnt.values())} 条 —— "
          + "、".join(f"{c}{n}" for c, n in cnt.most_common()))
    if not shown:
        print("没有可用选题：请翻新选题池，或直接让用户给一个主题。")
        return
    for i, t in enumerate(shown, 1):
        win = f" [{t['window'][0]}~{t['window'][1]}]" if t.get("window") else ""
        tag = "★时令" if in_window(t) else "  "
        print(f"{i:>2}. {tag} {t['id']:<7} {t['category']:<4} {t['title']}（{t['char_id']}）{win}")
        print(f"      角色：{t.get('character', '')}")
        print(f"      角度：{t.get('angle', '')}   种子：{' / '.join(t.get('seeds') or [])}")
    first = shown[0]
    print(f"\n推荐第 1 条：{first['id']}「{first['title']}」（{first['char_id']}）。"
          f"整套跑完 12/12 PASS 后执行：python scripts/pipeline.py topics --use {first['id']}")


def cmd_check(args):
    import platform
    print("Python", platform.python_version(), "|", platform.system())
    ok = True
    try:
        import PIL
        from PIL import Image, ImageDraw, ImageFont  # noqa: F401
        print("Pillow", PIL.__version__, "OK")
    except Exception as e:  # noqa: BLE001
        ok = False
        print("Pillow 缺失:", e, "→ python -m pip install pillow")
    try:
        import numpy
        print("numpy", numpy.__version__, "OK")
    except Exception as e:  # noqa: BLE001
        ok = False
        print("numpy 缺失:", e, "→ python -m pip install numpy")
    print("ENV OK —— 可以开始（不需要 Node.js）" if ok else "ENV MISSING —— 请先安装上面的缺项")
    sys.exit(0 if ok else 1)


def cmd_prompts(args):
    char = load_char(args.char)
    out_dir = resolve_out_dir(char, args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    exprs = char["expressions"]
    tips = {**DEFAULT_TIPS, **(char.get("tips") or {})}
    plan = gen_plan()
    for sp in plan:
        text = prompt_for_step(sp["step"], char, exprs, tips)
        (out_dir / sp["prompt"]).write_text(text + "\n", encoding="utf-8")
    (out_dir / "gen_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成 {len(plan)} 份提示词 → {out_dir}")
    for sp in plan:
        n = len((out_dir / sp["prompt"]).read_text(encoding="utf-8"))
        print(f"  图{sp['step']}  {sp['prompt']:<22} {sp['aspect']:<4} 建议 {sp['w']}×{sp['h']}  {n} 字  ← {sp['note']}")
    print("\n接下来：按 图0→图5 顺序生图（豆包电脑版默认用内置生图 Seedream 5.5），存成 " + " / ".join(RAW_FILES[i] for i in range(6)))
    print("图1~图5 的参考图都用 图0 生成后返回的那条图片 URL。")


def cmd_build(args):
    require_deps()
    char = load_char(args.char)
    out_dir = resolve_out_dir(char, args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "gif").mkdir(exist_ok=True)
    exprs = char["expressions"]
    tips = {**DEFAULT_TIPS, **(char.get("tips") or {})}
    screen = char.get("screen", "green")

    missing = [RAW_FILES[i] for i in range(1, 6) if not (out_dir / RAW_FILES[i]).exists()]
    if missing:
        sys.exit("ERROR: 缺生图原图：" + "、".join(missing) + "\n请先把 6 张生图结果按 _img0.png ~ _img5_tips.png 存进 run 目录。")
    f0 = out_dir / "_img0.png"
    if f0.exists():
        ok, msg = check_img0(f0)
        print(f"图0 量化自检：{'OK' if ok else '⚠ 需人工核对'} — {msg}")

    img1 = Image.open(out_dir / RAW_FILES[1]).convert("RGB")
    postprocess_image1(img1, out_dir, screen)
    gif_dir = out_dir / "gif"
    for old in gif_dir.glob("*.gif"):
        old.unlink()
    oks = []
    for gi, step in enumerate((2, 3, 4)):
        print(f"图{step} 切片（表情 {gi * 8 + 1:02d}–{gi * 8 + 8:02d}）...")
        _, ok = slice_grid(Image.open(out_dir / RAW_FILES[step]).convert("RGB"),
                           exprs[gi * 8:(gi + 1) * 8], gif_dir, gi * 8, args.dur)
        oks.append(ok)
    split_tips(Image.open(out_dir / RAW_FILES[5]).convert("RGB"), out_dir)
    make_overview(gif_dir, exprs, out_dir, char.get("name", ""))
    write_upload_text(char, exprs, tips, out_dir)
    if not args.no_zip:
        make_zip(out_dir, char["char_id"])
    ok = verify_outputs(out_dir)
    print(f"\n切片帧差自检：图2 {'OK' if oks[0] else '⚠'} / 图3 {'OK' if oks[1] else '⚠'} / 图4 {'OK' if oks[2] else '⚠'}")
    print("DONE" if ok else "DONE（有未通过项，见验收报告）")


def cmd_verify(args):
    require_deps()
    out_dir = Path(args.out_dir).resolve()
    ok = verify_outputs(out_dir)
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description="doubao-emojigo（表情工坊）· 微信动态表情包流水线（默认豆包电脑版 Seedream 5.5）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check", help="检查 Python / Pillow / numpy 是否就绪")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("topics", help="查看默认选题池（时令节日优先 + 类别轮换）或 --use <id> 标记已用")
    p.add_argument("--date", default=None, help="按指定日期（YYYY-MM-DD）排时令题，默认今天")
    p.add_argument("--category", default=None, help="只看某个类别：节日 / 职业 / 校园 / 生活 / 恋人角色")
    p.add_argument("--limit", type=int, default=8, help="列出前 N 条（默认 8，0=全部）")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.add_argument("--use", default=None, help="把某条选题标记为 used（整套验收 PASS 后再调）")
    p.set_defaults(func=cmd_topics)

    p = sub.add_parser("prompts", help="输出 6 份生图提示词 + gen_plan.json")
    p.add_argument("--char", required=True, help="角色配置 char.json 路径")
    p.add_argument("--out-dir", default=None, help="run 输出目录（省略则默认 ./emoji-output/<char_id>/）")
    p.set_defaults(func=cmd_prompts)

    p = sub.add_parser("build", help="读 _img0~_img5 原图 → 全部后处理 + 验收")
    p.add_argument("--char", required=True)
    p.add_argument("--out-dir", default=None, help="run 输出目录（省略则默认 ./emoji-output/<char_id>/）")
    p.add_argument("--dur", type=int, default=200, help="GIF 帧间隔 ms（默认 200）")
    p.add_argument("--no-zip", action="store_true")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("verify", help="只跑验收检查")
    p.add_argument("--out-dir", required=True)
    p.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()