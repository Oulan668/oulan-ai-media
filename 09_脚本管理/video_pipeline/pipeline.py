#!/usr/bin/env python
"""
pipeline.py — 全链路自动剪辑编排器

支持四种输入模式：
  --require: 自然语言需求 → AI Brain → editing_plan → 生成草稿
  --plan:    从 JSON 文件读取 editing_plan → 生成草稿
  --project: 旧版项目目录 → script_parser → 转换为 editing_plan → 生成草稿
  --topic:   热点选题 → AI Brain → PPT 幻灯片 → 画中画草稿

用法:
    python pipeline.py --require "冻干粉成本拆解口播，面向品牌方"
    python pipeline.py --plan output/editing_plan_20260508_120000.json
    python pipeline.py --project "03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
    python pipeline.py --plan plan.json --dry-run
    python pipeline.py --topic "冻干粉"
"""

import argparse
import json
import os
import sys
from datetime import datetime

from config_loader import load_config, get_draft_dir, get_material_root
from material_manager import MaterialManager


def run_from_plan(plan, config_path):
    """根据 editing_plan 生成剪映草稿。

    参数:
        plan: editing_plan 字典（已通过 parse_and_validate 验证）
        config_path: config.yaml 路径

    返回:
        dict: {
            "drafts": {平台名: 草稿名},
            "publish": {发布信息},
            "warnings": [警告信息列表],
            "report": "markdown格式报告"
        }
    """
    from draft_generator import DraftGenerator

    config = load_config(config_path)

    # 扫描素材库
    try:
        material_root = get_material_root(config)
    except FileNotFoundError:
        material_root = ""
    material_mgr = MaterialManager(material_root)
    material_mgr.scan()

    gen = DraftGenerator(config_path)

    # 生成草稿（一个项目，使用第一个平台的尺寸）
    meta = plan.get("meta", {})
    platforms = meta.get("platforms", ["抖音"])
    primary_platform = platforms[0] if platforms else "抖音"
    draft_name = meta.get("theme", "untitled")
    drafts = {}
    warnings = []

    try:
        result_name = gen.generate_from_plan(plan, material_mgr,
                                              draft_name=draft_name,
                                              platform=primary_platform)
        for p in platforms:
            drafts[p] = result_name
    except Exception as e:
        msg = f"草稿生成失败: {e}"
        print(f"[Pipeline] {msg}")
        warnings.append(msg)
        for p in platforms:
            drafts[p] = None

    # 检查 B-roll 匹配
    for seg in plan.get("timeline", []):
        hint = seg.get("broll_hint")
        if hint:
            matched = material_mgr.find_broll(hint)
            if not matched:
                warnings.append(f"段落{seg['index']}的B-roll '{hint}' 无匹配素材")

    # ---- 引擎调度 ----
    engine_results = {}

    # 音频引擎 — BGM 处理
    audio_plan = plan.get("audio", {})
    bgm_style = audio_plan.get("bgm_style", "轻节奏")
    bgm_volume = audio_plan.get("bgm_volume", 0.25)
    total_dur = max(seg["end"] for seg in plan.get("timeline", [])) if plan.get("timeline") else 60

    bgm_processed = None
    try:
        from audio_engine import process_bgm
        # 用 material_mgr 查找 BGM
        bgm_files = material_mgr.find_bgm(bgm_style)
        if bgm_files:
            bgm_processed = process_bgm(bgm_files[0], total_dur, volume=bgm_volume)
    except Exception as e:
        warnings.append(f"音频引擎异常: {e}")

    engine_results["audio"] = {
        "bgm_style": bgm_style,
        "bgm_volume": bgm_volume,
        "duration": total_dur,
        "bgm_processed_path": bgm_processed.path if bgm_processed else None,
    }

    # 素材引擎 — CLIP/关键词匹配 B-roll
    try:
        from material_engine import SemanticMatcher
        matcher = SemanticMatcher(material_root=material_mgr.root if material_mgr.root else None)
        broll_matches = []
        for seg in plan.get("timeline", []):
            hint = seg.get("broll_hint")
            if hint:
                matched = matcher.match(hint, top_k=1)
                if matched:
                    broll_matches.append({
                        "segment_index": seg["index"],
                        "hint": hint,
                        "matched_path": matched[0].path,
                        "score": matched[0].score,
                        "method": matched[0].method,
                    })
        engine_results["broll_matching"] = broll_matches
    except Exception as e:
        warnings.append(f"素材引擎异常: {e}")

    # 封面引擎 — 生成封面图
    cover_plan = plan.get("cover")
    cover_result = None
    if cover_plan:
        try:
            from cover_engine import generate_cover
            # 找第一个平台的口播视频（如果有）
            oral_files = material_mgr.find_oral_material(meta.get("theme", ""))
            if not oral_files:
                oral_files = material_mgr.find_oral_material("")
            video_path = oral_files[0] if oral_files else None

            if video_path:
                cover_result = generate_cover(
                    video_path=video_path,
                    frame_sec=cover_plan.get("frame_sec", 2),
                    text=cover_plan.get("text", meta.get("theme", "")),
                    platform=platforms[0] if platforms else "抖音",
                )
        except Exception as e:
            warnings.append(f"封面引擎异常: {e}")

    engine_results["cover"] = {
        "frame_sec": cover_plan.get("frame_sec", 2) if cover_plan else None,
        "text": cover_plan.get("text", "") if cover_plan else "",
        "generated_path": cover_result.path if cover_result else None,
    }

    # 发布文案引擎
    publish = plan.get("publish", {})
    try:
        from publish_engine import generate_publish_copy
        publish_results = {}
        for platform in platforms:
            pub = generate_publish_copy(plan, platform, config_path)
            publish_results[platform] = {
                "title": pub.title,
                "description": pub.description,
                "tags": pub.tags,
            }
        engine_results["publish"] = publish_results
        # 用第一个平台的文案覆盖 publish
        if publish_results:
            first_plat = list(publish_results.keys())[0]
            publish = publish_results[first_plat]
    except Exception as e:
        warnings.append(f"文案引擎异常: {e}")

    # 生成报告
    report = _generate_report(plan, drafts, warnings, engine_results)

    return {
        "drafts": drafts,
        "publish": publish,
        "warnings": warnings,
        "report": report,
        "engine_results": engine_results,
    }


def _generate_report(plan, drafts, warnings, engine_results=None):
    """生成 markdown 格式的执行报告。"""
    meta = plan.get("meta", {})
    lines = []
    lines.append("# 剪辑执行报告")
    lines.append("")
    lines.append(f"- **主题**: {meta.get('theme', 'N/A')}")
    lines.append(f"- **类型**: {meta.get('video_type', 'N/A')}")
    lines.append(f"- **目标时长**: {meta.get('duration_target', 'N/A')}秒")
    lines.append(f"- **平台**: {', '.join(meta.get('platforms', []))}")
    lines.append(f"- **生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    lines.append("## 生成结果")
    lines.append("")
    for platform, name in drafts.items():
        status = f"`{name}`" if name else "失败"
        lines.append(f"- **{platform}**: {status}")
    lines.append("")

    lines.append("## 时间线概览")
    lines.append("")
    for seg in plan.get("timeline", []):
        style_label = {
            "hook": "HOOK",
            "body": "BODY",
            "data": "DATA",
            "cta": "CTA",
        }
        label = style_label.get(seg.get("subtitle_style", ""), "SEG")
        broll = f" [B-roll: {seg['broll_hint']}]" if seg.get("broll_hint") else ""
        lines.append(
            f"- {label} [{seg['start']}s-{seg['end']}s] "
            f"{seg.get('dialogue', '')[:30]}{broll}"
        )
    lines.append("")

    if warnings:
        lines.append("## 警告")
        lines.append("")
        for w in warnings:
            lines.append(f"- {w}")
        lines.append("")

    publish = plan.get("publish", {})
    lines.append("## 发布信息")
    lines.append("")
    lines.append(f"- **标题**: {publish.get('title', 'N/A')}")
    lines.append(f"- **描述**: {publish.get('description', 'N/A')}")
    lines.append(f"- **标签**: {', '.join(publish.get('tags', []))}")

    if engine_results:
        lines.append("")
        lines.append("## 引擎执行结果")
        lines.append("")

        if "publish" in engine_results:
            lines.append("### 文案生成")
            lines.append("")
            for plat, copy in engine_results["publish"].items():
                lines.append(f"- **{plat}**: {copy.get('title', 'N/A')}")
                if copy.get("tags"):
                    lines.append(f"  标签: {', '.join(copy['tags'])}")
            lines.append("")

        if "cover" in engine_results:
            lines.append("### 封面")
            lines.append("")
            cover = engine_results["cover"]
            lines.append(f"- 截取时间: {cover.get('frame_sec', 'N/A')}s")
            lines.append(f"- 文字: {cover.get('text', 'N/A')}")
            if cover.get("generated_path"):
                lines.append(f"- 生成文件: `{cover['generated_path']}`")
            lines.append("")

        if "audio" in engine_results:
            lines.append("### 音频")
            lines.append("")
            audio = engine_results["audio"]
            lines.append(f"- BGM 风格: {audio.get('bgm_style', 'N/A')}")
            lines.append(f"- 音量: {audio.get('bgm_volume', 'N/A')}")
            if audio.get("bgm_processed_path"):
                lines.append(f"- 处理后文件: `{audio['bgm_processed_path']}`")
            lines.append("")

        if "broll_matching" in engine_results and engine_results["broll_matching"]:
            lines.append("### B-roll 匹配")
            lines.append("")
            for m in engine_results["broll_matching"]:
                score = f"{m['score']:.2f}"
                lines.append(
                    f"- 段落{m['segment_index']}: \"{m['hint']}\" → "
                    f"`{os.path.basename(m['matched_path'])}` "
                    f"(相似度 {score}, {m['method']})"
                )
            lines.append("")

    return "\n".join(lines)


def _legacy_to_plan(parsed):
    """将 script_parser.parse_project() 的输出转换为 editing_plan 格式。

    参数:
        parsed: script_parser.parse_project() 的返回值

    返回:
        dict: editing_plan 格式
    """
    timeline = []
    for seg in parsed.get("timeline", []):
        timeline.append({
            "index": seg.get("index", 0),
            "start": seg.get("start", 0),
            "end": seg.get("end", 0),
            "type": seg.get("type", "a_roll"),
            "shot": seg.get("shot", ""),
            "dialogue": seg.get("dialogue", ""),
            "subtitle_style": seg.get("subtitle_style", "body"),
            "broll_hint": None,
        })

    video_type = parsed.get("video_type", "oral")
    platform_raw = parsed.get("platform", "抖音")
    platforms = [p.strip() for p in platform_raw.split("/")]

    return {
        "meta": {
            "theme": parsed.get("title", "未命名"),
            "video_type": video_type,
            "duration_target": parsed.get("duration", 60),
            "platforms": platforms,
            "hook_strategy": "legacy模式",
        },
        "timeline": timeline,
        "audio": {
            "bgm_style": parsed.get("video_type", "oral"),
            "bgm_volume": 0.25,
            "sfx_hints": [],
        },
        "publish": {
            "title": parsed.get("title", ""),
            "description": "",
            "tags": [],
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description="全链路自动剪辑编排器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
用法示例:
  python pipeline.py --require "冻干粉成本拆解口播，面向品牌方"
  python pipeline.py --plan output/editing_plan_xxx.json
  python pipeline.py --project "03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
  python pipeline.py --plan plan.json --dry-run
        """,
    )

    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument("--require", type=str, metavar="需求",
                             help="自然语言需求，调用 AI Brain 生成剪辑方案")
    mode_group.add_argument("--plan", type=str, metavar="JSON文件",
                             help="从 JSON 文件读取 editing_plan")
    mode_group.add_argument("--project", type=str, metavar="项目目录",
                             help="旧版项目目录，通过 script_parser 解析")
    mode_group.add_argument("--transcribe-only", type=str, metavar="视频文件",
                             help="仅转录视频，输出时间轴文字（不生成草稿）")
    mode_group.add_argument("--topic", type=str, metavar="关键词",
                             help="热点选题模式：爬虫选题 → AI 口播稿 → PPT 幻灯片 → 画中画草稿")

    parser.add_argument("--platforms", default=None,
                         help="目标平台，逗号分隔（覆盖方案中的平台设置）")
    parser.add_argument("--config", default=None,
                         help="配置文件路径")
    parser.add_argument("--dry-run", action="store_true",
                         help="仅打印方案，不执行生成")
    parser.add_argument("--video", type=str, metavar="视频文件",
                         help="口播视频文件路径，配合 --require 使用时自动转录")
    parser.add_argument("--whisper-model", default="base",
                         help="Whisper 模型大小 (tiny/base/small/medium/large-v3)")
    parser.add_argument("--hf", action="store_true",
                         help="使用 HyperFrames 渲染动画视频（替代静态 PPT 截图）")

    args = parser.parse_args()
    config_path = args.config or os.path.join(os.path.dirname(__file__), "config.yaml")

    print("=" * 60)
    print("  商业级自动剪辑系统 — Pipeline 编排器")
    print("=" * 60)
    print()

    # ---- 根据模式获取 editing_plan ----
    plan = None

    if args.require:
        print("[模式] AI Brain — 自然语言需求")
        print(f"[需求] {args.require}")

        transcript = None
        if args.video:
            print(f"[转录] 正在转录: {args.video}")
            from transcribe import transcribe_video
            transcript = transcribe_video(args.video, model_size=args.whisper_model)
            print(f"[转录] 完成 — {len(transcript.segments)} 个片段, "
                  f"语言: {transcript.language}, 时长: {transcript.duration}秒")

        print()
        from ai_brain import generate_editing_plan
        plan = generate_editing_plan(args.require, config_path, transcript=transcript)

        # 保存方案到文件
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        plan_path = os.path.join(output_dir, f"editing_plan_{ts}.json")
        with open(plan_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"[保存] 方案已保存: {plan_path}")
        print()

    elif args.plan:
        print(f"[模式] 文件输入 — {args.plan}")
        with open(args.plan, "r", encoding="utf-8") as f:
            raw = f.read()
        from ai_brain import parse_and_validate
        plan = parse_and_validate(raw)
        print("[验证] 方案验证通过")
        print()

    elif args.project:
        print(f"[模式] 旧版项目 — {args.project}")
        from script_parser import parse_project
        parsed = parse_project(args.project)
        plan = _legacy_to_plan(parsed)
        print("[转换] 项目已转换为 editing_plan 格式")
        print()

    elif args.transcribe_only:
        print(f"[模式] 仅转录 — {args.transcribe_only}")
        from transcribe import transcribe_video, transcript_to_timeline
        result = transcribe_video(args.transcribe_only, model_size=args.whisper_model)
        print(f"语言: {result.language}, 时长: {result.duration}秒, 共 {len(result.segments)} 个片段")
        print()
        for seg in result.segments:
            print(f"  [{seg.start:6.1f}s - {seg.end:6.1f}s] {seg.text}")

        # 保存转录结果
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join(output_dir, f"transcript_{ts}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({
                "language": result.language,
                "duration": result.duration,
                "segments": [
                    {"index": s.index, "start": s.start, "end": s.end, "text": s.text}
                    for s in result.segments
                ],
                "full_text": result.full_text,
            }, f, ensure_ascii=False, indent=2)
        print(f"\n转录结果已保存: {out_path}")
        return

    elif args.topic:
        print(f"[模式] 热点选题 — 关键词: {args.topic}")
        print()

        # Step 1: 热点选题
        print("[Step 1/4] 热点爬取 + AI 选题...")
        from topic_scout import load_crawl_data, load_customer_profiles, generate_topics

        crawl_data = load_crawl_data()
        print(f"  爬虫数据: {crawl_data['total']} 条")

        profiles = load_customer_profiles()
        print(f"  客户画像: {len(profiles)} 字符")

        topics = generate_topics(crawl_data, profiles, config_path)
        # generate_topics 返回 list[dict]
        if isinstance(topics, dict):
            topics = topics.get("topics", [])
        print(f"  生成选题: {len(topics)} 个")

        # 选择第一个选题（或按关键词匹配最佳选题）
        selected = None
        if args.topic:
            for t in topics:
                if args.topic.lower() in t.get("title", "").lower():
                    selected = t
                    break
        if not selected:
            selected = topics[0] if topics else {}

        print(f"  选中选题: {selected.get('title', 'N/A')}")
        print()

        # Step 2: AI Brain 生成 editing_plan
        print("[Step 2/4] AI 生成口播稿 + 剪辑方案...")
        from ai_brain import generate_editing_plan

        topic_prompt = (
            f"选题: {selected.get('title', args.topic)}\n"
            f"角度: {selected.get('angle', '')}\n"
            f"目标客户: {selected.get('target_customer', '')}\n"
            f"痛点: {selected.get('pain_point', '')}\n"
            f"大纲: {', '.join(selected.get('outline', []))}"
        )
        plan = generate_editing_plan(topic_prompt, config_path)

        # 保存方案
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        plan_path = os.path.join(output_dir, f"editing_plan_{ts}.json")
        with open(plan_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)
        print(f"  方案已保存: {plan_path}")
        print()

        # Step 3: 生成 PPT 幻灯片 / HyperFrames 视频
        if args.hf:
            print("[Step 3/4] 生成 HyperFrames 动画视频...")
            from hyperframes_generator import generate_project, render_video

            hf_dir = generate_project(plan)
            print(f"  HF 项目已生成: {hf_dir}")

            print("[Step 4/4] 渲染 MP4...")
            mp4_path = render_video(hf_dir)
            print(f"  视频已渲染: {mp4_path}")
            slide_images = []
            draft_name = None
        else:
            print("[Step 3/4] 生成 PPT 幻灯片...")
            from slide_generator import render_slides

            slides_dir = os.path.join(output_dir, "slides", ts)
            slide_images = render_slides(plan, output_dir=slides_dir)
            print(f"  幻灯片已生成: {len(slide_images)} 张")
            print()

            # Step 4: 生成画中画剪映草稿
            print("[Step 4/4] 生成画中画剪映草稿...")
            from draft_generator import DraftGenerator

            config = load_config(config_path)
            try:
                material_root = get_material_root(config)
            except FileNotFoundError:
                material_root = ""
            material_mgr = MaterialManager(material_root)
            material_mgr.scan()

            gen = DraftGenerator(config_path)
            meta = plan.get("meta", {})
            platforms = meta.get("platforms", ["抖音"])
            primary_platform = platforms[0] if platforms else "抖音"

            draft_name = gen.generate_with_slides(
                plan, material_mgr, slide_images,
                draft_name=meta.get("theme", args.topic),
                platform=primary_platform,
            )
            print(f"  草稿已生成: {draft_name}")
        print()

        # 保存报告
        meta = plan.get("meta", {})
        report_lines = [
            f"# 选题模式执行报告",
            f"",
            f"- **关键词**: {args.topic}",
            f"- **选中选题**: {selected.get('title', 'N/A')}",
            f"- **角度**: {selected.get('angle', 'N/A')}",
            f"- **目标客户**: {selected.get('target_customer', 'N/A')}",
        ]
        if args.hf:
            report_lines.append(f"- **渲染**: HyperFrames ({mp4_path})")
        else:
            report_lines.append(f"- **幻灯片**: {len(slide_images)} 张")
            report_lines.append(f"- **草稿**: {draft_name}")
        platforms = meta.get("platforms", ["抖音"])
        report_lines.append(f"- **平台**: {platforms[0] if platforms else '抖音'}")
        report_lines.append("")
        report_lines.append("## 时间线")
        report_lines.append("")
        for seg in plan.get("timeline", []):
            report_lines.append(
                f"- [{seg.get('start', 0)}s-{seg.get('end', 0)}s] "
                f"({seg.get('subtitle_style', '')}) {seg.get('dialogue', '')[:40]}"
            )

        report_path = os.path.join(output_dir, f"report_topic_{ts}.md")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(report_lines))
        print(f"  报告已保存: {report_path}")

        print()
        print("=" * 60)
        print("  选题模式完成！")
        print("=" * 60)
        return

    # ---- dry-run ----
    if args.dry_run:
        print("[Dry Run] 剪辑方案预览:")
        print("-" * 40)
        meta = plan.get("meta", {})
        print(f"主题: {meta.get('theme')}")
        print(f"类型: {meta.get('video_type')}")
        print(f"目标时长: {meta.get('duration_target')}秒")
        print(f"平台: {', '.join(meta.get('platforms', []))}")
        print()
        print("时间线:")
        for seg in plan.get("timeline", []):
            broll = f" [B-roll: {seg['broll_hint']}]" if seg.get("broll_hint") else ""
            print(f"  {seg['index']:2d}. [{seg['start']:3d}s-{seg['end']:3d}s] "
                  f"({seg.get('subtitle_style', 'body'):4s}) "
                  f"{seg.get('dialogue', '')[:40]}{broll}")
        print()
        audio = plan.get("audio", {})
        print(f"BGM: {audio.get('bgm_style')} (音量 {audio.get('bgm_volume', 0.25)})")
        print()
        publish = plan.get("publish", {})
        print(f"发布标题: {publish.get('title')}")
        print(f"标签: {', '.join(publish.get('tags', []))}")
        print()
        print("[Dry Run] 未执行草稿生成。")
        return

    # ---- 覆盖平台 ----
    if args.platforms:
        platforms = [p.strip() for p in args.platforms.split(",")]
        plan["meta"]["platforms"] = platforms
        print(f"[覆盖] 目标平台: {', '.join(platforms)}")
        print()

    # ---- 执行 ----
    result = run_from_plan(plan, config_path)

    # ---- 输出结果 ----
    print()
    print("-" * 60)
    print("  执行结果")
    print("-" * 60)
    for platform, name in result["drafts"].items():
        status = name if name else "失败"
        print(f"  {platform}: {status}")

    if result["warnings"]:
        print()
        print("  警告:")
        for w in result["warnings"]:
            print(f"    - {w}")

    print()
    publish = result.get("publish", {})
    print(f"  发布标题: {publish.get('title', 'N/A')}")
    print(f"  标签: {', '.join(publish.get('tags', []))}")

    # 保存报告
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir, f"report_{ts}.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(result["report"])
    print(f"\n  报告已保存: {report_path}")

    print()
    print("=" * 60)
    print("  完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
