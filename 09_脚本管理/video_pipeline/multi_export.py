"""多平台输出 — 生成3个平台版本的剪映草稿"""
import os
import yaml

PLATFORM_CONFIG = {
    "抖音": {"width": 1080, "height": 1920, "suffix": "抖音"},
    "视频号": {"width": 1080, "height": 1920, "suffix": "视频号"},
    "B站": {"width": 1920, "height": 1080, "suffix": "B站"},
}


def generate_multi_platform(parsed_data, material_mgr, config_path, platforms=None):
    """为多个平台生成剪映草稿

    Args:
        parsed_data: script_parser输出
        material_mgr: MaterialManager实例
        config_path: config.yaml路径
        platforms: 平台列表，默认["抖音", "视频号"]

    Returns:
        dict: {平台名: 草稿名}
    """
    if platforms is None:
        platforms = ["抖音", "视频号"]

    from draft_generator import DraftGenerator

    gen = DraftGenerator(config_path)
    results = {}

    for platform in platforms:
        title = parsed_data.get("title", "未命名")
        draft_name = f"{title}_{PLATFORM_CONFIG[platform]['suffix']}"

        try:
            gen.generate(parsed_data, material_mgr,
                         draft_name=draft_name, platform=platform)
            results[platform] = draft_name
            print(f"  {platform}版本已生成: {draft_name}")
        except Exception as e:
            print(f"  {platform}版本生成失败: {e}")
            results[platform] = None

    return results


def auto_export(draft_names, config_path, output_dir=None):
    """通过JianyingController自动导出视频（需要剪映已打开）

    Args:
        draft_names: dict {平台名: 草稿名}
        config_path: config.yaml路径
        output_dir: 输出目录

    Returns:
        dict: {平台名: 输出文件路径}
    """
    try:
        from pyJianYingDraft import JianyingController, ExportResolution, ExportFramerate
    except ImportError:
        print("  警告: JianyingController不可用，跳过自动导出")
        return {}

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if output_dir is None:
        output_dir = config.get("output_dir", "./output")
    os.makedirs(output_dir, exist_ok=True)

    controller = JianyingController()
    results = {}

    for platform, draft_name in draft_names.items():
        if draft_name is None:
            continue

        output_path = os.path.join(output_dir, f"{draft_name}.mp4")

        try:
            controller.export_draft(
                draft_name,
                output_path,
                resolution=ExportResolution.EDIT_1080P,
                framerate=ExportFramerate.FPS_30,
                timeout=600,
            )
            results[platform] = output_path
            print(f"  {platform}导出完成: {output_path}")
        except Exception as e:
            print(f"  {platform}导出失败（请确保剪映已打开）: {e}")
            results[platform] = None

    return results
