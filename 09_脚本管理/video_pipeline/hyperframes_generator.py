"""hyperframes_generator.py — 从 editing_plan 生成 HyperFrames 视频组合

将 editing_plan 的 timeline 转换为 HyperFrames HTML 组合，支持 GSAP 动画，
然后通过 `npx hyperframes render` 渲染为 MP4。
"""
import os
import json
import subprocess
import shutil
from html import escape as html_escape


HF_WIDTH = 1920
HF_HEIGHT = 1080
GSAP_CDN = "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"
FONT_CDN = "https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;700;900&display=block"


def _esc(text):
    """HTML 转义"""
    return html_escape(str(text), quote=True)


def generate_project(plan, output_dir=None):
    """从 editing_plan 生成完整的 HyperFrames 项目。

    参数:
        plan: editing_plan 字典
        output_dir: 输出目录，默认 output/hyperframes_<theme>

    返回:
        output_dir: 项目目录路径
    """
    meta = plan.get("meta", {})
    timeline = plan.get("timeline", [])
    if not timeline:
        raise ValueError("editing_plan.timeline 为空")

    if output_dir is None:
        theme = meta.get("theme", "video")
        safe_theme = "".join(c for c in theme if c.isalnum() or c in "-_ ")[:30]
        output_dir = os.path.join(os.path.dirname(__file__), "output", f"hf_{safe_theme}")

    os.makedirs(output_dir, exist_ok=True)
    comp_dir = os.path.join(output_dir, "compositions")
    os.makedirs(comp_dir, exist_ok=True)

    # 计算总时长
    total_duration = max(seg.get("end", 0) for seg in timeline)

    # 生成各场景子组合
    scene_files = []
    for seg in timeline:
        scene_html = _render_scene(seg, total_duration)
        fname = f"scene_{seg['index']:02d}.html"
        fpath = os.path.join(comp_dir, fname)
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(scene_html)
        scene_files.append(fname)

    # 生成根 index.html
    index_html = _render_root(plan, timeline, scene_files, total_duration)
    with open(os.path.join(output_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    return output_dir


def _render_root(plan, timeline, scene_files, total_duration):
    """生成根 index.html"""
    meta = plan.get("meta", {})
    theme = _esc(meta.get("theme", ""))

    # 构建子组合引用
    scene_divs = []
    for seg, fname in zip(timeline, scene_files):
        idx = seg["index"]
        start = seg["start"]
        dur = seg["end"] - seg["start"]
        scene_divs.append(
            f'      <div id="scene-{idx}"\n'
            f'        class="scene-layer"\n'
            f'        data-composition-id="scene-{idx}"\n'
            f'        data-composition-src="compositions/{fname}"\n'
            f'        data-start="{start}"\n'
            f'        data-duration="{dur}"\n'
            f'        data-track-index="1"\n'
            f'        data-width="{HF_WIDTH}"\n'
            f'        data-height="{HF_HEIGHT}"\n'
            f'        style="position:absolute;top:0;left:0;width:100%;height:100%;">\n'
            f'      </div>'
        )

    # 构建 captions（口播字幕）
    caption_divs = _render_captions(timeline)

    # 构建转场 GSAP
    transitions_tl = _render_transitions_js(timeline)

    scenes_html = "\n\n".join(scene_divs)
    captions_html = "\n".join(caption_divs)

    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width={HF_WIDTH}, height={HF_HEIGHT}" />
  <title>{theme}</title>
  <script src="{GSAP_CDN}"></script>
  <link href="{FONT_CDN}" rel="stylesheet" />
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    html, body {{
      margin: 0;
      width: {HF_WIDTH}px;
      height: {HF_HEIGHT}px;
      overflow: hidden;
      background: #0a0a0a;
      font-family: "Noto Sans SC", sans-serif;
    }}
    .scene-layer {{
      position: absolute;
      top: 0; left: 0;
      width: 100%; height: 100%;
    }}
    .brand-footer {{
      position: absolute;
      bottom: 30px;
      width: 100%;
      text-align: center;
      font-size: 22px;
      color: rgba(255,255,255,0.25);
      letter-spacing: 4px;
      z-index: 100;
      pointer-events: none;
    }}
    .caption-bar {{
      position: absolute;
      bottom: 80px;
      left: 0; right: 0;
      display: flex;
      justify-content: center;
      z-index: 90;
      pointer-events: none;
    }}
    .caption-text {{
      font-size: 40px;
      font-weight: 700;
      color: #ffffff;
      text-shadow: 0 2px 8px rgba(0,0,0,0.7);
      text-align: center;
      padding: 8px 32px;
      background: rgba(0,0,0,0.45);
      border-radius: 12px;
      opacity: 0;
    }}
  </style>
</head>
<body>
  <div id="master-root"
    data-composition-id="main"
    data-start="0"
    data-duration="{total_duration}"
    data-width="{HF_WIDTH}"
    data-height="{HF_HEIGHT}">

{scenes_html}

    <!-- Captions -->
    <div class="caption-bar"
      data-composition-id="captions"
      data-start="0"
      data-duration="{total_duration}"
      data-track-index="10">
      <div id="caption-text" class="caption-text"></div>
    </div>

    <!-- Brand -->
    <div class="brand-footer">欧兰化妆品 · OEM/ODM</div>
  </div>

  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});

    // 字幕切换
    const capEl = document.getElementById("caption-text");
{chr(10).join(caption_divs)}

    // 转场
{transitions_tl}

    window.__timelines["main"] = tl;
  </script>
</body>
</html>'''


def _render_captions(timeline):
    """生成字幕 GSAP 代码（返回 JS 行列表）"""
    lines = []
    for seg in timeline:
        dialogue = _esc(seg.get("dialogue", ""))
        if not dialogue:
            continue
        start = seg["start"]
        end = seg["end"]
        # 淡入
        lines.append(f'    tl.set(capEl, {{ innerText: "{dialogue}" }}, {start});')
        lines.append(f'    tl.to(capEl, {{ opacity: 1, duration: 0.3, ease: "power2.out" }}, {start});')
        # 淡出（最后 0.3 秒）
        fade_out = max(start + 0.1, end - 0.3)
        lines.append(f'    tl.to(capEl, {{ opacity: 0, duration: 0.3, ease: "power2.in" }}, {fade_out});')
    return lines


def _render_transitions_js(timeline):
    """生成场景间转场 GSAP 代码"""
    lines = []
    for i in range(len(timeline) - 1):
        seg = timeline[i]
        next_seg = timeline[i + 1]
        switch_time = seg["end"]
        # 当前场景淡出
        lines.append(
            f'    tl.to("#scene-{seg["index"]}", '
            f'{{ opacity: 0, duration: 0.3, ease: "power2.in" }}, {switch_time - 0.3});'
        )
        # 下一场景淡入
        lines.append(
            f'    tl.fromTo("#scene-{next_seg["index"]}", '
            f'{{ opacity: 0 }}, {{ opacity: 1, duration: 0.3, ease: "power2.out" }}, {switch_time});'
        )
    return "\n".join(lines)


def _render_scene(seg, total_duration):
    """生成单个场景子组合 HTML"""
    idx = seg["index"]
    style = seg.get("subtitle_style", "body")
    duration = seg["end"] - seg["start"]
    slide_content = seg.get("slide_content")

    # 根据 style 选择渲染函数
    if slide_content:
        if style == "hook":
            body_html, scene_css, scene_js = _scene_rich_hook(idx, slide_content)
        elif style == "data":
            body_html, scene_css, scene_js = _scene_rich_data(idx, slide_content)
        elif style == "cta":
            body_html, scene_css, scene_js = _scene_rich_cta(idx, slide_content)
        else:
            body_html, scene_css, scene_js = _scene_rich_body(idx, slide_content)
    else:
        # 回退：从 dialogue 渲染
        body_html, scene_css, scene_js = _scene_fallback(idx, style, seg.get("dialogue", ""))

    comp_id = f"scene-{idx}"

    return f'''<template id="{comp_id}-template">
  <div data-composition-id="{comp_id}"
    data-width="{HF_WIDTH}"
    data-height="{HF_HEIGHT}"
    data-duration="{duration}"
    style="position: absolute; top: 0; left: 0; width: {HF_WIDTH}px; height: {HF_HEIGHT}px; overflow: hidden;">

    <div class="scene-bg"></div>
    <div class="scene-content">
{body_html}
    </div>

    <style>
      [data-composition-id="{comp_id}"] .scene-bg {{
        position: absolute;
        top: 0; left: 0;
        width: 100%; height: 100%;
        background: linear-gradient(160deg, #0a0a0a 0%, #1a1a2e 50%, #0a0a0a 100%);
        z-index: 0;
      }}
      [data-composition-id="{comp_id}"] .scene-bg::before {{
        content: '';
        position: absolute;
        width: 500px; height: 500px;
        background: radial-gradient(circle, rgba(0,122,255,0.12) 0%, transparent 70%);
        top: 5%; right: -5%;
        border-radius: 50%;
      }}
      [data-composition-id="{comp_id}"] .scene-content {{
        position: absolute;
        top: 0; left: 0;
        width: 100%; height: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        padding: 80px 120px;
        box-sizing: border-box;
        z-index: 1;
      }}
{scene_css}
    </style>

    <script src="{GSAP_CDN}"></script>
    <script>
      (function() {{
        const tl = gsap.timeline({{ paused: true }});
        const cid = '[data-composition-id="{comp_id}"]';
{scene_js}
        window.__timelines = window.__timelines || {{}};
        window.__timelines["{comp_id}"] = tl;
      }})();
    </script>
  </div>
</template>'''


# ============================================================
# Rich scene renderers
# ============================================================

def _scene_rich_hook(idx, sc):
    """hook 精美版：大数字 + 标题 + 副标题"""
    num = _esc(sc.get("highlight_number", ""))
    unit = _esc(sc.get("highlight_unit", ""))
    title = _esc(sc.get("title", ""))
    subtitle = _esc(sc.get("subtitle", ""))

    body = []
    if num:
        body.append(f'      <div class="big-number">{num}</div>')
    if unit:
        body.append(f'      <div class="data-unit">{unit}</div>')
    if title:
        body.append(f'      <div class="hook-title">{title}</div>')
    if subtitle:
        body.append(f'      <div class="subtitle-line">{subtitle}</div>')

    css = f"""
      [data-composition-id="scene-{idx}"] .big-number {{
        font-size: 200px; font-weight: 900; line-height: 1;
        background: linear-gradient(135deg, #ff6b6b, #ffa500);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      }}
      [data-composition-id="scene-{idx}"] .data-unit {{
        font-size: 56px; color: rgba(255,255,255,0.6); margin-top: 8px; margin-bottom: 24px;
      }}
      [data-composition-id="scene-{idx}"] .hook-title {{
        font-size: 60px; font-weight: 700; color: #fff; margin-top: 20px; line-height: 1.4; max-width: 1400px; text-align: center;
      }}
      [data-composition-id="scene-{idx}"] .subtitle-line {{
        font-size: 30px; color: rgba(255,255,255,0.5); margin-top: 16px; letter-spacing: 2px;
      }}"""

    js = f"""
        tl.from(cid + ' .big-number', {{ scale: 0.3, opacity: 0, duration: 0.6, ease: "back.out(1.7)" }}, 0);
        tl.from(cid + ' .data-unit', {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0.3);
        tl.from(cid + ' .hook-title', {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.4);
        tl.from(cid + ' .subtitle-line', {{ y: 20, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0.6);"""

    return "\n".join(body), css, js


def _scene_rich_body(idx, sc):
    """body 精美版：标题 + 成分卡片列表"""
    title = _esc(sc.get("title", ""))
    subtitle = _esc(sc.get("subtitle", ""))
    points = sc.get("points", [])

    body = []
    if title:
        body.append(f'      <div class="body-title">{title}</div>')
    if subtitle:
        body.append(f'      <div class="body-subtitle">{subtitle}</div>')

    for i, pt in enumerate(points):
        icon = _esc(pt.get("icon", "▸"))
        label = _esc(pt.get("label", ""))
        value = _esc(pt.get("value", ""))
        body.append(
            f'      <div class="ingredient-card">'
            f'<div class="icon-circle">{icon}</div>'
            f'<div><div class="card-label">{label}</div>'
            f'<div class="card-value">{value}</div></div>'
            f'</div>'
        )

    css = f"""
      [data-composition-id="scene-{idx}"] .scene-content {{
        padding: 60px 160px;
      }}
      [data-composition-id="scene-{idx}"] .body-title {{
        font-size: 52px; font-weight: 700; color: #fff; margin-bottom: 10px;
      }}
      [data-composition-id="scene-{idx}"] .body-subtitle {{
        font-size: 26px; color: rgba(255,255,255,0.5); margin-bottom: 40px;
      }}
      [data-composition-id="scene-{idx}"] .ingredient-card {{
        width: 100%;
        background: rgba(255,255,255,0.06);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px;
        padding: 24px 32px;
        margin-bottom: 16px;
        display: flex; align-items: center; gap: 24px;
      }}
      [data-composition-id="scene-{idx}"] .icon-circle {{
        width: 56px; height: 56px; border-radius: 50%;
        background: rgba(0,122,255,0.15);
        display: flex; align-items: center; justify-content: center;
        font-size: 28px; flex-shrink: 0;
      }}
      [data-composition-id="scene-{idx}"] .card-label {{
        font-size: 22px; color: rgba(255,255,255,0.5); margin-bottom: 4px;
      }}
      [data-composition-id="scene-{idx}"] .card-value {{
        font-size: 34px; font-weight: 700; color: #fff;
      }}"""

    # GSAP 动画：卡片逐个滑入
    js_lines = []
    if title:
        js_lines.append(f'        tl.from(cid + " .body-title", {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0);')
    if subtitle:
        js_lines.append(f'        tl.from(cid + " .body-subtitle", {{ y: 20, opacity: 0, duration: 0.3, ease: "power3.out" }}, 0.15);')
    for i in range(len(points)):
        delay = 0.2 + i * 0.15
        js_lines.append(
            f'        tl.from(cid + " .ingredient-card:nth-child({i + 3 + (1 if title else 0) + (1 if subtitle else 0)})"'
            f', {{ x: -60, opacity: 0, duration: 0.4, ease: "power3.out" }}, {delay});'
        )
    # 简化：用 stagger
    js = f"""
        tl.from(cid + ' .ingredient-card', {{ x: -60, opacity: 0, duration: 0.4, ease: "power3.out", stagger: 0.12 }}, 0.25);"""
    if title:
        js = f"""
        tl.from(cid + ' .body-title', {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0);{js}"""

    return "\n".join(body), css, js


def _scene_rich_data(idx, sc):
    """data 精美版：大数字 + 对比表"""
    title = _esc(sc.get("title", ""))
    number = _esc(sc.get("number", ""))
    unit = _esc(sc.get("unit", ""))
    desc = _esc(sc.get("desc", ""))
    comparison = sc.get("comparison", [])

    body = []
    if title:
        body.append(f'      <div class="data-title">{title}</div>')
    if number:
        body.append(f'      <div class="data-value">{number}</div>')
    if unit:
        body.append(f'      <div class="data-unit">{unit}</div>')
    if desc:
        body.append(f'      <div class="data-desc">{desc}</div>')
    if comparison:
        rows = ""
        for i, row in enumerate(comparison):
            cls = "comparison-row highlight" if i == 0 else "comparison-row"
            rlabel = _esc(row.get("label", ""))
            rvalue = _esc(row.get("value", ""))
            rows += f'<div class="{cls}"><span class="comp-label">{rlabel}</span><span class="comp-value">{rvalue}</span></div>'
        body.append(f'      <div class="comparison-table">{rows}</div>')

    css = f"""
      [data-composition-id="scene-{idx}"] .data-title {{
        font-size: 40px; font-weight: 700; color: #fff; margin-bottom: 12px;
      }}
      [data-composition-id="scene-{idx}"] .data-value {{
        font-size: 160px; font-weight: 900; line-height: 1;
        background: linear-gradient(135deg, #34c759, #30d158);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      }}
      [data-composition-id="scene-{idx}"] .data-unit {{
        font-size: 48px; color: rgba(255,255,255,0.6); margin-top: 8px; margin-bottom: 20px;
      }}
      [data-composition-id="scene-{idx}"] .data-desc {{
        font-size: 30px; color: rgba(255,255,255,0.5); margin-bottom: 30px;
      }}
      [data-composition-id="scene-{idx}"] .comparison-table {{
        width: 100%; max-width: 900px; margin-top: 10px;
      }}
      [data-composition-id="scene-{idx}"] .comparison-row {{
        display: flex; justify-content: space-between; align-items: center;
        padding: 18px 28px; margin-bottom: 12px;
        background: rgba(255,255,255,0.05); border-radius: 14px;
        border-left: 4px solid rgba(52,199,89,0.5);
      }}
      [data-composition-id="scene-{idx}"] .comparison-row.highlight {{
        border-left-color: #34c759; background: rgba(52,199,89,0.1);
      }}
      [data-composition-id="scene-{idx}"] .comp-label {{
        font-size: 28px; color: rgba(255,255,255,0.6);
      }}
      [data-composition-id="scene-{idx}"] .comp-value {{
        font-size: 32px; font-weight: 700; color: #fff;
      }}
      [data-composition-id="scene-{idx}"] .comparison-row.highlight .comp-value {{
        color: #34c759;
      }}"""

    js = ""
    if number:
        js += f"""
        tl.from(cid + ' .data-value', {{ y: 60, opacity: 0, duration: 0.6, ease: "power3.out" }}, 0);"""
    if comparison:
        js += f"""
        tl.from(cid + ' .comparison-row', {{ x: -40, opacity: 0, duration: 0.4, ease: "power3.out", stagger: 0.15 }}, 0.3);"""

    return "\n".join(body), css, js


def _scene_rich_cta(idx, sc):
    """cta 精美版：标题 + 场景描述 + 按钮"""
    title = _esc(sc.get("title", ""))
    scene_desc = _esc(sc.get("scene_desc", ""))
    button_text = _esc(sc.get("button_text", "私信我 →"))

    body = []
    if title:
        body.append(f'      <div class="cta-title">{title}</div>')
    if scene_desc:
        body.append(f'      <div class="scene-desc">{scene_desc}</div>')
    body.append(f'      <div class="cta-button">{button_text}</div>')

    css = f"""
      [data-composition-id="scene-{idx}"] .cta-title {{
        font-size: 52px; font-weight: 700; color: #fff; margin-bottom: 16px; line-height: 1.4; text-align: center;
      }}
      [data-composition-id="scene-{idx}"] .scene-desc {{
        font-size: 30px; color: rgba(255,255,255,0.6); margin-bottom: 40px; text-align: center; max-width: 1000px;
      }}
      [data-composition-id="scene-{idx}"] .cta-button {{
        display: inline-block; padding: 22px 60px;
        background: linear-gradient(135deg, #007AFF, #5856D6);
        border-radius: 50px; font-size: 38px; font-weight: 700; color: #fff;
      }}"""

    js = f"""
        tl.from(cid + ' .cta-title', {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0);
        tl.from(cid + ' .scene-desc', {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0.2);
        tl.from(cid + ' .cta-button', {{ scale: 0.7, opacity: 0, duration: 0.5, ease: "back.out(1.7)" }}, 0.4);"""

    return "\n".join(body), css, js


def _scene_fallback(idx, style, dialogue):
    """无 slide_content 时的回退渲染"""
    text = _esc(dialogue)

    if style == "hook":
        body = f'      <div class="big-number">{text}</div>'
        css = f"""
      [data-composition-id="scene-{idx}"] .big-number {{
        font-size: 72px; font-weight: 900; color: #fff; text-align: center; line-height: 1.4;
      }}"""
        js = f"""
        tl.from(cid + ' .big-number', {{ scale: 0.8, opacity: 0, duration: 0.5, ease: "back.out(1.7)" }}, 0);"""

    elif style == "data":
        body = f'      <div class="data-text">{text}</div>'
        css = f"""
      [data-composition-id="scene-{idx}"] .data-text {{
        font-size: 64px; font-weight: 700; color: #34c759; text-align: center; line-height: 1.4;
      }}"""
        js = f"""
        tl.from(cid + ' .data-text', {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0);"""

    elif style == "cta":
        body = f'      <div class="cta-text">{text}</div>\n      <div class="cta-btn">私信我 →</div>'
        css = f"""
      [data-composition-id="scene-{idx}"] .cta-text {{
        font-size: 56px; font-weight: 700; color: #fff; text-align: center; margin-bottom: 40px;
      }}
      [data-composition-id="scene-{idx}"] .cta-btn {{
        display: inline-block; padding: 20px 56px;
        background: linear-gradient(135deg, #007AFF, #5856D6);
        border-radius: 50px; font-size: 36px; font-weight: 700; color: #fff;
      }}"""
        js = f"""
        tl.from(cid + ' .cta-text', {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0);
        tl.from(cid + ' .cta-btn', {{ scale: 0.7, opacity: 0, duration: 0.5, ease: "back.out(1.7)" }}, 0.3);"""

    else:  # body
        body = f'      <div class="body-text">{text}</div>'
        css = f"""
      [data-composition-id="scene-{idx}"] .body-text {{
        font-size: 56px; font-weight: 700; color: #fff; text-align: center; line-height: 1.5; max-width: 1400px;
      }}"""
        js = f"""
        tl.from(cid + ' .body-text', {{ y: 30, opacity: 0, duration: 0.4, ease: "power3.out" }}, 0);"""

    return body, css, js


def render_video(project_dir, output_path=None):
    """调用 `npx hyperframes render` 渲染 MP4。

    参数:
        project_dir: HyperFrames 项目目录
        output_path: 输出 MP4 路径，默认 <project_dir>/output.mp4
    """
    if output_path is None:
        output_path = os.path.join(project_dir, "output.mp4")

    cmd = ["npx", "hyperframes", "render", "-o", output_path]
    result = subprocess.run(
        cmd,
        cwd=project_dir,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(f"hyperframes render 失败:\n{result.stderr}")

    return output_path


if __name__ == "__main__":
    import sys

    plan_path = sys.argv[1] if len(sys.argv) > 1 else None
    if not plan_path:
        print("用法: python hyperframes_generator.py <editing_plan.json> [--render]")
        sys.exit(1)

    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    should_render = "--render" in sys.argv

    print(f"生成 HyperFrames 项目: {len(plan.get('timeline', []))} 个场景")
    project_dir = generate_project(plan)
    print(f"项目目录: {project_dir}")

    if should_render:
        print("渲染 MP4...")
        mp4_path = render_video(project_dir)
        print(f"完成: {mp4_path}")
    else:
        print("预览: npx hyperframes preview")
        print("渲染: npx hyperframes render -o output.mp4")
