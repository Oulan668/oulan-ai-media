"""cover_engine.py — 封面引擎

职责：从视频截取关键帧 + 叠加文字 → 封面图
"""
import os
import tempfile
from dataclasses import dataclass

from ffmpeg_utils import check_ffmpeg, run_ffmpeg


# 平台 → (width, height)
COVER_SIZES = {
    "抖音": (1080, 1920),
    "视频号": (1080, 1920),
    "快手": (1080, 1920),
    "B站": (1920, 1080),
    "bilibili": (1920, 1080),
    "小红书": (1080, 1440),
}


@dataclass
class CoverResult:
    """封面生成结果"""
    path: str | None
    width: int
    height: int
    text: str


def generate_cover(video_path, frame_sec, text, platform="抖音"):
    """从视频截取关键帧并叠加文字生成封面

    参数:
        video_path: 源视频路径
        frame_sec: 截取时间点（秒）
        text: 封面文字
        platform: 平台名称

    返回:
        CoverResult，path 为 None 表示生成失败
    """
    w, h = COVER_SIZES.get(platform, (1080, 1920))

    if not video_path or not os.path.isfile(video_path):
        return CoverResult(path=None, width=w, height=h, text=text)

    if not check_ffmpeg():
        print("[CoverEngine] ffmpeg 不可用，跳过封面生成")
        return CoverResult(path=None, width=w, height=h, text=text)

    try:
        out_path = os.path.join(tempfile.gettempdir(), "pipeline_cover.png")

        # 转义文字中的特殊字符
        safe_text = text.replace("'", "'\\''").replace(":", "\\:")

        # 截取帧 + 缩放到目标尺寸 + 叠加半透明背景 + 文字
        drawtext = (
            f"drawtext=text='{safe_text}'"
            f":fontsize=h/12"
            f":fontcolor=white"
            f":borderw=4"
            f":bordercolor=black"
            f":x=(w-text_w)/2"
            f":y=(h-text_h)/2"
        )

        run_ffmpeg([
            "-ss", str(frame_sec),
            "-i", video_path,
            "-vframes", "1",
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,{drawtext}",
            "-q:v", "2",
            out_path,
        ])

        return CoverResult(path=out_path, width=w, height=h, text=text)
    except Exception as e:
        print(f"[CoverEngine] 封面生成失败: {e}")
        return CoverResult(path=None, width=w, height=h, text=text)
