"""
script_parser.py — 解析oulan-video生成的Markdown视频项目目录
输出结构化的剪辑指令（字典）

支持格式：
  - 02_视频脚本.md：frontmatter + 【段落】格式
  - 03_拍摄准备单.md：分镜表 + B-roll表
"""

import os
import re
from typing import Any


# ---------- 工具函数 ----------

def _parse_timecode(tc: str) -> tuple[int, int]:
    """
    解析时间码，返回 (start秒, end秒)

    支持格式：
      "0-3s"       → (0, 3)
      "0:00-0:03"  → (0, 3)
      "1:30-2:00"  → (90, 120)
    """
    tc = tc.strip()

    # 格式1: "0-3s" 或 "15-20s"
    m = re.match(r'^(\d+)-(\d+)s$', tc)
    if m:
        return int(m.group(1)), int(m.group(2))

    # 格式2: "0:00-0:03" (mm:ss-mm:ss)
    m = re.match(r'^(\d+):(\d+)-(\d+):(\d+)$', tc)
    if m:
        start = int(m.group(1)) * 60 + int(m.group(2))
        end = int(m.group(3)) * 60 + int(m.group(4))
        return start, end

    return 0, 0


def _parse_frontmatter(text: str) -> dict[str, str]:
    """解析 YAML frontmatter（--- 之间的内容），支持中文键"""
    m = re.match(r'^---\s*\n(.*?)\n---', text, re.DOTALL)
    if not m:
        return {}

    fm: dict[str, str] = {}
    for line in m.group(1).split('\n'):
        if ':' in line:
            key, _, val = line.partition(':')
            fm[key.strip()] = val.strip()
    return fm


def _parse_md_table(block: str) -> list[dict[str, str]]:
    """
    解析一个 Markdown 表格文本块，返回 list of dict。
    自动跳过分隔行（|---|---|）。
    """
    lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
    if len(lines) < 3:
        return []

    # 提取表头
    headers = [h.strip() for h in lines[0].split('|') if h.strip()]

    rows = []
    for line in lines[2:]:  # 跳过表头和分隔行
        cells = [c.strip() for c in line.split('|')]
        # cells[0] 可能是空（行首 |），过滤掉
        cells = [c for c in cells if c != '']
        if len(cells) >= len(headers):
            row = {headers[i]: cells[i] for i in range(len(headers))}
            rows.append(row)
    return rows


def _detect_subtitle_style(index: int, dialogue: str, note: str) -> str:
    """
    检测字幕样式：
      - 第一个段落 → "hook"
      - 备注含"CTA"或"引导" → "cta"
      - 台词含"数据""倍""复购率"等关键词 → "data"
      - 其他 → "body"
    """
    if index == 1:
        return "hook"

    if re.search(r'CTA|引导', note):
        return "cta"

    if re.search(r'数据|倍|复购率|省|广告费|成本差', dialogue):
        return "data"

    return "body"


# ---------- 主解析函数 ----------

VIDEO_TYPE_MAP = {
    "口播": "oral",
    "vlog": "vlog",
    "Vlog": "vlog",
    "VLOG": "vlog",
    "访谈": "interview",
    "客户案例": "case",
}


def _parse_script(filepath: str) -> dict[str, Any]:
    """
    解析 02_视频脚本.md，返回：
      {frontmatter, sections: {段名: 原始文本}}
    """
    with open(filepath, encoding='utf-8') as f:
        text = f.read()

    fm = _parse_frontmatter(text)

    # 提取【段落】，用 --- 分隔的区块
    # 模式：【开头钩子】...  直到下一个 --- 或文件末尾
    sections: dict[str, str] = {}
    # 按 --- 分割区块
    blocks = re.split(r'\n---\s*\n', text)

    for block in blocks:
        block = block.strip()
        m = re.match(r'【([^】]+)】', block)
        if m:
            name = m.group(1)
            # 去掉段落标记行本身，保留正文
            body = re.sub(r'^【[^】]+】\s*\n?', '', block)
            sections[name] = body.strip()

    return {"frontmatter": fm, "sections": sections}


def _parse_prep(filepath: str) -> dict[str, Any]:
    """
    解析 03_拍摄准备单.md，返回：
      {shot_table_rows, broll_rows}
    """
    with open(filepath, encoding='utf-8') as f:
        text = f.read()

    # 提取分镜表（## 1. 分镜表 下面的表格）
    shot_rows = []
    broll_rows = []

    # 分割各节
    parts = re.split(r'---\s*\n', text)

    for part in parts:
        # 找分镜表
        if '分镜表' in part or re.search(r'\|\s*镜号\s*\|', part):
            table_match = re.search(r'(\|.*镜号.*\|.*\n\|[-\s|]+\|.*\n(?:\|.*\|.*\n?)+)', part)
            if table_match:
                shot_rows = _parse_md_table(table_match.group(1))

        # 找 B-roll 表
        if 'B-roll' in part or 'b-roll' in part.lower():
            table_match = re.search(r'(\|\s*编号\s*\|.*\n\|[-\s|]+\|.*\n(?:\|.*\|.*\n?)+)', part)
            if table_match:
                broll_rows = _parse_md_table(table_match.group(1))

    return {"shot_rows": shot_rows, "broll_rows": broll_rows}


def _map_subtitle_style(index: int, dialogue: str, note: str) -> str:
    """给分镜段落分配字幕样式"""
    if index == 1:
        return "hook"
    note_lower = note.lower()
    if 'cta' in note_lower or '引导' in note:
        return "cta"
    if '数据' in dialogue or '倍' in dialogue or '省' in dialogue:
        return "data"
    return "body"


def _is_broll(scene: str) -> bool:
    """判断画面内容是否为B-roll"""
    return 'b-roll' in scene.lower() or 'B-roll' in scene


def parse_project(project_dir: str) -> dict[str, Any]:
    """
    解析视频项目目录，返回结构化的剪辑指令。

    参数:
        project_dir: 项目目录路径（如 .../2026-05-04_oral_冻干粉成本拆解）

    返回:
        dict，包含 video_type, total_duration, duration, title, platform,
               timeline, broll, full_script
    """
    # 读取两个关键文件
    script_path = os.path.join(project_dir, "02_视频脚本.md")
    prep_path = os.path.join(project_dir, "03_拍摄准备单.md")

    script_data = _parse_script(script_path)
    prep_data = _parse_prep(prep_path)

    fm = script_data["frontmatter"]
    sections = script_data["sections"]

    # --- 基础字段 ---
    title = fm.get("标题", "")
    platform = fm.get("平台", "")
    duration_str = fm.get("时长", "60秒")

    # 解析时长（"60秒" → 60）
    dur_match = re.search(r'(\d+)', duration_str)
    duration = int(dur_match.group(1)) if dur_match else 60

    # 视频类型映射
    vt_raw = fm.get("视频类型", "")
    video_type = VIDEO_TYPE_MAP.get(vt_raw, "oral")

    # --- Timeline ---
    timeline = []
    for row in prep_data["shot_rows"]:
        idx = int(row.get("镜号", 0))
        start, end = _parse_timecode(row.get("时间码", ""))
        scene = row.get("画面内容", "")
        seg_type = "b_roll" if _is_broll(scene) else "a_roll"
        dialogue = row.get("台词要点", "")
        note = row.get("备注", "")
        shot = row.get("景别", "")

        subtitle_style = _map_subtitle_style(idx, dialogue, note)

        timeline.append({
            "index": idx,
            "start": start,
            "end": end,
            "type": seg_type,
            "shot": shot,
            "scene": scene,
            "dialogue": dialogue,
            "note": note,
            "subtitle_style": subtitle_style,
        })

    # --- B-roll ---
    broll = []
    for row in prep_data["broll_rows"]:
        b_id = row.get("编号", "")
        desc = row.get("内容", "")
        dur_raw = row.get("时长", "0")
        dur_m = re.search(r'(\d+)', dur_raw)
        b_dur = int(dur_m.group(1)) if dur_m else 0

        insert_raw = row.get("插入时机", "")
        ins_m = re.search(r'(\d+)', insert_raw)
        insert_at = int(ins_m.group(1)) if ins_m else 0

        broll.append({
            "id": b_id,
            "description": desc,
            "duration": b_dur,
            "insert_at_shot": insert_at,
        })

    # --- Total duration ---
    total_duration = duration
    if timeline:
        total_duration = max(seg["end"] for seg in timeline)

    return {
        "video_type": video_type,
        "total_duration": total_duration,
        "duration": duration,
        "title": title,
        "platform": platform,
        "timeline": timeline,
        "broll": broll,
        "full_script": sections,
    }


# ---------- CLI ----------
if __name__ == "__main__":
    import json, sys
    proj = sys.argv[1] if len(sys.argv) > 1 else r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
    result = parse_project(proj)
    print(json.dumps(result, ensure_ascii=False, indent=2))
