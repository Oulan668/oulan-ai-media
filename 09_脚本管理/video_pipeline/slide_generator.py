"""slide_generator.py — HTML 幻灯片生成 + Playwright 截图

将 editing_plan 的 timeline 转换为 Apple 风格 PPT 图片序列。
"""
import os
import re
from dataclasses import dataclass


SLIDES_DIR = os.path.join(os.path.dirname(__file__), "slides")
TEMPLATE_PATH = os.path.join(SLIDES_DIR, "base.html")
STYLE_PATH = os.path.join(SLIDES_DIR, "style.css")

SLIDE_WIDTH = 1080
SLIDE_HEIGHT = 1920


@dataclass
class SlideImage:
    """单张幻灯片截图"""
    path: str
    index: int
    style: str  # hook/body/data/cta
    duration: int  # 对应段落时长（秒）


def _render_slide_html(seg):
    """将一个 timeline 段落转为 HTML 片段。"""
    style = seg.get("subtitle_style", "body")
    dialogue = seg.get("dialogue", "")
    # 提取数字（用于 hook/data 样式的大数字）
    numbers = re.findall(r'\d+\.?\d*', dialogue)

    if style == "hook":
        big_num = numbers[0] if numbers else ""
        num_html = f'<div class="big-number">{big_num}</div>' if big_num else ""
        content = f'{num_html}<div class="title">{dialogue}</div>'

    elif style == "data":
        value = numbers[0] if numbers else ""
        unit_match = re.search(r'(\d+\.?\d*)\s*(元|块|倍|%|个|种|年|天|秒|年|万|亿|块钱|百分点)', dialogue)
        unit = unit_match.group(2) if unit_match else ""
        value_html = f'<div class="data-value">{value}</div>' if value else ""
        unit_html = f'<div class="data-unit">{unit}</div>' if unit else ""
        content = f'{value_html}{unit_html}<div class="data-desc">{dialogue}</div>'

    elif style == "cta":
        content = (
            f'<div class="cta-text">{dialogue}</div>'
            f'<div class="cta-button">私信我 →</div>'
        )

    else:  # body — 要点列表
        # 尝试按句号/分号/换行拆分要点
        parts = re.split(r'[。；;\n]', dialogue)
        parts = [p.strip() for p in parts if p.strip()]
        icons = ["▸", "▸", "▸"]
        items = ""
        for i, part in enumerate(parts[:3]):
            icon = icons[i] if i < len(icons) else "▸"
            items += f'<li><span class="icon">{icon}</span>{part}</li>'
        content = f'<div class="title"></div><ul class="points">{items}</ul>'

    return content, style


def _build_full_html(content, style):
    """构建完整的 HTML 页面（内联 CSS，不依赖外部文件）。"""
    # 读取 CSS
    css = ""
    if os.path.isfile(STYLE_PATH):
        with open(STYLE_PATH, "r", encoding="utf-8") as f:
            css = f.read()

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<style>{css}</style>
</head>
<body>
<div class="slide {style}">
    {content}
</div>
<div class="brand">欧兰化妆品 · OEM/ODM</div>
</body>
</html>"""


def render_slides(plan, output_dir=None):
    """为 editing_plan 的每个段落生成幻灯片截图。

    参数:
        plan: editing_plan 字典
        output_dir: 截图输出目录，默认 plan 同级 slides/ 子目录

    返回:
        list[SlideImage]
    """
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "output", "slides")
    os.makedirs(output_dir, exist_ok=True)

    timeline = plan.get("timeline", [])
    if not timeline:
        return []

    # 先生成所有 HTML
    html_files = []
    for seg in timeline:
        content, style = _render_slide_html(seg)
        html = _build_full_html(content, style)
        html_path = os.path.join(output_dir, f"slide_{seg['index']:02d}.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        html_files.append((seg, html_path, style))

    # Playwright 批量截图
    screenshots = _screenshot_all(html_files, output_dir)

    return screenshots


def _screenshot_all(html_files, output_dir):
    """用 Playwright 批量截图。"""
    from playwright.sync_api import sync_playwright

    slides = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": SLIDE_WIDTH, "height": SLIDE_HEIGHT},
            device_scale_factor=1,
        )

        for seg, html_path, style in html_files:
            png_path = os.path.join(output_dir, f"slide_{seg['index']:02d}.png")
            page.goto(f"file:///{html_path}")
            page.wait_for_timeout(500)  # 等待 CSS 动画
            page.screenshot(path=png_path, type="png")

            slides.append(SlideImage(
                path=png_path,
                index=seg["index"],
                style=style,
                duration=seg["end"] - seg["start"],
            ))

        browser.close()

    return slides


if __name__ == "__main__":
    import json
    import sys

    plan_path = sys.argv[1] if len(sys.argv) > 1 else None
    if not plan_path:
        print("用法: python slide_generator.py <editing_plan.json>")
        sys.exit(1)

    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    print(f"生成幻灯片: {len(plan.get('timeline', []))} 页")
    slides = render_slides(plan)
    for s in slides:
        print(f"  [{s.index:2d}] {s.style:4s} {s.duration}s → {os.path.basename(s.path)}")
    print(f"完成: {len(slides)} 张截图")
