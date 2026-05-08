#!/usr/bin/env python
"""全链路自动剪辑 — 主控脚本

用法:
    python video_pipeline.py <项目目录> [--platforms 抖音,视频号] [--export]
    python video_pipeline.py 03_创作区/视频/2026-05-04_oral_冻干粉成本拆解
    python video_pipeline.py 03_创作区/视频/2026-05-04_oral_冻干粉成本拆解 --export
"""
import argparse
import os
import sys

from config_loader import load_config, get_draft_dir, get_material_root
from script_parser import parse_project
from material_manager import MaterialManager

try:
    from multi_export import generate_multi_platform, auto_export
    HAS_MULTI_EXPORT = True
except ImportError:
    HAS_MULTI_EXPORT = False


def _generate_multi_platform(parsed, material_mgr, config_path, platforms=None):
    """内联版：为每个平台生成剪映草稿"""
    from draft_generator import DraftGenerator

    gen = DraftGenerator(config_path)
    if platforms is None:
        platforms = ["抖音", "视频号"]

    results = {}
    for platform in platforms:
        draft_name = gen.generate(parsed, material_mgr, platform=platform)
        results[platform] = draft_name

    return results


def _auto_export(draft_results, config_path):
    """内联版：自动导出（提示用户手动操作，因为剪映导出需要GUI自动化）"""
    print("  [提示] 剪映导出需手动操作或配置GUI自动化工具")
    print("  已生成草稿，请在剪映中手动导出")
    return {platform: None for platform in draft_results}


def main():
    parser = argparse.ArgumentParser(description="全链路自动剪辑工作流")
    parser.add_argument("project_dir", help="视频项目目录路径")
    parser.add_argument("--platforms", default="抖音,视频号",
                        help="目标平台，逗号分隔（默认: 抖音,视频号）")
    parser.add_argument("--export", action="store_true",
                        help="自动导出视频（需要剪映已打开）")
    parser.add_argument("--config", default=None,
                        help="配置文件路径（默认: 同目录下config.yaml）")
    parser.add_argument("--draft-name", default=None,
                        help="自定义草稿名称")
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project_dir)
    platforms = [p.strip() for p in args.platforms.split(",")]

    # 选择multi_export或内联实现
    if HAS_MULTI_EXPORT:
        generate_fn = generate_multi_platform
        export_fn = auto_export
    else:
        generate_fn = _generate_multi_platform
        export_fn = _auto_export

    print("=" * 50)
    print("  全链路自动剪辑工作流")
    print("=" * 50)
    print()

    # 1. 加载配置
    print("[1/5] 加载配置...")
    config = load_config(args.config)
    try:
        draft_dir = get_draft_dir(config)
        material_root = get_material_root(config)
        print(f"  剪映草稿目录: {draft_dir}")
        print(f"  素材库目录: {material_root}")
    except FileNotFoundError as e:
        print(f"  错误: {e}")
        sys.exit(1)

    # 2. 解析脚本
    print()
    print("[2/5] 解析脚本...")
    try:
        parsed = parse_project(project_dir)
        print(f"  视频类型: {parsed['video_type']}")
        print(f"  标题: {parsed['title']}")
        print(f"  总时长: {parsed['total_duration']}秒")
        print(f"  时间线段落数: {len(parsed['timeline'])}")
        print(f"  B-roll数: {len(parsed['broll'])}")
    except FileNotFoundError as e:
        print(f"  错误: {e}")
        sys.exit(1)

    # 3. 扫描素材
    print()
    print("[3/5] 扫描素材库...")
    material_mgr = MaterialManager(material_root)
    material_mgr.scan()
    broll_matches = material_mgr.match_broll(parsed.get("broll", []))
    matched_count = sum(1 for b in broll_matches if b.get("matched_file"))
    print(f"  B-roll匹配: {matched_count}/{len(broll_matches)}")
    if matched_count < len(broll_matches):
        for b in broll_matches:
            if not b.get("matched_file"):
                print(f"    未匹配: {b['id']} - {b['description']}")

    # 4. 生成剪映草稿
    print()
    print("[4/5] 生成剪映草稿...")
    config_path = args.config or os.path.join(os.path.dirname(__file__), "config.yaml")
    draft_results = generate_fn(
        parsed, material_mgr, config_path, platforms=platforms,
    )

    # 5. 自动导出（可选）
    if args.export:
        print()
        print("[5/5] 自动导出视频...")
        export_results = export_fn(draft_results, config_path)
        for platform, path in export_results.items():
            if path:
                print(f"  {platform}: {path}")
    else:
        print()
        print("[5/5] 跳过自动导出（使用 --export 参数启用）")

    # 完成
    print()
    print("=" * 50)
    print("  完成！")
    print("=" * 50)
    print()
    print("下一步：")
    print("  1. 打开剪映专业版")
    print("  2. 在草稿列表中找到刚生成的项目")
    print("  3. 检查时间轴、字幕、BGM")
    print("  4. 补充缺失的B-roll素材")
    print("  5. 微调转场和节奏")
    print("  6. 导出发布")


if __name__ == "__main__":
    main()
