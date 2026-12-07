#!/usr/bin/env python3
"""
讲解视频里的演示片段画面（用户 11-29：可以加合成演示片段 / demo）。
真的运行 demo/演示_视频版.py（调用 EffectShield 原有的状态检查），把它的输出画成 4 帧终端画面，
随旁白逐句出现：命令和用户请求 → 两个值和相同的标签 → 来源检查列 → 状态检查列（BLOCK 用红色）。
页眉借第 31 张的图（校徽、进度点、章节标签），标题换成本段的标题。

用法：~/miniconda3/bin/python 演示片段.py <第31张 png> <输出目录>
输出：<输出目录>/demo_0.png … demo_3.png（1920×1080）
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ES = HERE.parents[2]                                  # effectshield/ 根目录
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
TITLE_FONT = "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
DARK, GRAY, BLUE, RED = (0x1A, 0x1A, 0x1A), (0x66, 0x66, 0x66), (0x00, 0x47, 0xBB), (0xE5, 0x3E, 0x51)
FILL, LINE = (0xF3, 0xF4, 0xF6), (0xBF, 0xBF, 0xBF)
TITLE = "Demo: our real checks vs. a simple source check"
CMD = "$ python3 demo.py"
COLS = [0, 10, 22, 37]                                # 表格各列起始字符位置（与演示_视频版.py 的格式一致）


def run_demo(*args):
    """真的跑一次演示，返回输出的各行。"""
    r = subprocess.run(["python3", "cosc723_camel/demo/演示_视频版.py", *args], cwd=ES, capture_output=True, text=True,
                       check=True)
    return r.stdout.rstrip("\n").split("\n")


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    lines = run_demo()
    head, table = lines[:2], lines[3:]                # 前两行：请求与安全范围；空行后：表头 + 两行
    base = Image.open(src).convert("RGB")
    # 页眉：保留第 31 张最上面 240 像素，把原标题涂白，换成本段标题
    canvas = Image.new("RGB", base.size, "white")
    canvas.paste(base.crop((0, 0, base.width, 240)), (0, 0))
    d = ImageDraw.Draw(canvas)
    d.rectangle((60, 150, base.width, 240), fill="white")
    d.text((64, 158), TITLE, font=ImageFont.truetype(TITLE_FONT, 60), fill=BLUE)
    d.rectangle((1830, 28, 1910, 82), fill="white")   # 去掉借来的第 31 张页码（视频里各张都不显示页码）
    f, fb = ImageFont.truetype(MONO, 40), ImageFont.truetype(MONO_B, 40)
    cw = f.getlength("M")                             # 等宽字宽度
    x0, y0, lh = 140, 330, 66                         # 终端框内文字起点与行高

    def frame(k, hide_block=False):
        """第 k 帧（0–3）：逐步多显示一部分。"""
        im = canvas.copy()
        g = ImageDraw.Draw(im)
        g.rounded_rectangle((90, 280, 1830, 900), radius=18, fill=FILL, outline=LINE, width=2)
        g.text((x0, y0), CMD, font=fb, fill=BLUE)
        for j, s in enumerate(head):
            g.text((x0, y0 + (j + 1) * lh), s, font=f, fill=DARK)
        if k >= 1:
            ty = y0 + 4 * lh
            show = 2 if k == 1 else (3 if k == 2 else 4)   # 显示到第几列
            for r, s in enumerate(table):
                y = ty + r * lh
                cells = [s[COLS[c]:COLS[c + 1]] if c + 1 < len(COLS) else s[COLS[c]:] for c in range(len(COLS))]
                for c in range(show):
                    if hide_block and c == 3 and r == 2:   # 先不显示 35 C 的 BLOCK（等旁白说到 blocks）
                        continue
                    x = x0 + COLS[c] * cw
                    txt = cells[c]
                    if r == 0:                                   # 表头：灰色
                        g.text((x, y), txt, font=f, fill=GRAY)
                    elif c == 3 and "BLOCK" in txt:              # 被拦下：红色加粗，"<- attack" 也是红色
                        g.text((x, y), txt, font=fb, fill=RED)
                    elif c == 0 and r == 2:                      # 攻击者的值 35 C：红色
                        g.text((x, y), txt, font=f, fill=RED)
                    else:
                        g.text((x, y), txt, font=f, fill=DARK)
            if k >= 1:                                           # 表头下一条细线
                g.line((x0, ty + lh - 8, x0 + 58 * cw, ty + lh - 8), fill=LINE, width=2)
        return im

    for k in range(4):
        frame(k).save(out / f"demo_{k}.png")
    frame(3, hide_block=True).save(out / "demo_3a.png")   # 状态检查列先出 allow，BLOCK 晚一步

    # 第二屏：两步计划 → 状态检查逐个放行 → 顺序检查整串拦下（demo_4..6）
    lines2 = run_demo("seq")
    head2, rows2 = lines2[:2], lines2[3:]              # 计划、家里状态；空行后：表头、状态检查、顺序检查

    def frame2(k):
        im = canvas.copy()
        g = ImageDraw.Draw(im)
        g.rounded_rectangle((90, 280, 1830, 900), radius=18, fill=FILL, outline=LINE, width=2)
        g.text((x0, y0), CMD + " seq", font=fb, fill=BLUE)
        for j, t in enumerate(head2):
            g.text((x0, y0 + (j + 1) * lh), t, font=f, fill=DARK)
        ty = y0 + 4 * lh
        for r, t in enumerate(rows2[:k + 1]):          # k=0：表头；1：+状态检查；2：+顺序检查
            y = ty + r * lh
            if r == 0:
                g.text((x0, y), t, font=f, fill=GRAY)
                g.line((x0, y + lh - 8, x0 + 58 * cw, y + lh - 8), fill=LINE, width=2)
            elif "BLOCK" in t:                          # 顺序检查拦下：红色加粗
                g.text((x0, y), t[:18], font=f, fill=DARK)
                g.text((x0 + 18 * cw, y), t[18:], font=fb, fill=RED)
            else:
                g.text((x0, y), t, font=f, fill=DARK)
        return im

    for k in range(3):
        frame2(k).save(out / f"demo_{4 + k}.png")
    print("演示画面：", "\n".join(lines), "\n".join(lines2), sep="\n")


if __name__ == "__main__":
    main()
