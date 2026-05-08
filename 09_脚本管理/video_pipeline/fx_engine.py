"""fx_engine.py — 特效引擎

职责：用 ffmpeg 渲染文字动画特效为视频片段
"""
import os
import tempfile
from dataclasses import dataclass

from ffmpeg_utils import check_ffmpeg, run_ffmpeg


@dataclass
class FxResult:
    """特效渲染结果"""
    path: str | None
    type: str
    duration: int


def render_text_pop(text, duration=3, width=1080, height=1920):
    """渲染文字弹出动画

    参数:
        text: 弹出的文字内容
        duration: 片段时长（秒）
        width/height: 画布尺寸

    返回:
        FxResult
    """
    if not check_ffmpeg():
        return FxResult(path=None, type="text_pop", duration=duration)

    try:
        out_path = os.path.join(tempfile.gettempdir(), f"pipeline_fx_textpop_{abs(hash(text)) % 10000}.mp4")
        safe = text.replace("'", "'\\''").replace(":", "\\:")

        # 文字从0.5秒开始出现
        drawtext = (
            f"drawtext=text='{safe}'"
            f":fontsize=h/8"
            f":fontcolor=white"
            f":borderw=5"
            f":bordercolor=black"
            f":x=(w-text_w)/2"
            f":y=(h-text_h)/2"
            f":enable='between(t,0.5,{duration - 0.5})'"
        )

        run_ffmpeg([
            "-f", "lavfi",
            "-i", f"color=c=black:s={width}x{height}:d={duration}:r=30",
            "-vf", drawtext,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-t", str(duration),
            out_path,
        ])
        return FxResult(path=out_path, type="text_pop", duration=duration)
    except Exception as e:
        print(f"[FxEngine] 文字弹出渲染失败: {e}")
        return FxResult(path=None, type="text_pop", duration=duration)


def render_keyword_highlight(text, duration=3, width=1080, height=1920):
    """渲染关键词高亮

    参数:
        text: 高亮的文字
        duration: 片段时长（秒）
        width/height: 画布尺寸

    返回:
        FxResult
    """
    if not check_ffmpeg():
        return FxResult(path=None, type="keyword_highlight", duration=duration)

    try:
        out_path = os.path.join(tempfile.gettempdir(), f"pipeline_fx_highlight_{abs(hash(text)) % 10000}.mp4")
        safe = text.replace("'", "'\\''").replace(":", "\\:")

        # 金色文字 + 红色边框 + 背景高亮
        drawtext = (
            f"drawtext=text='{safe}'"
            f":fontsize=h/10"
            f":fontcolor=yellow"
            f":borderw=4"
            f":bordercolor=red"
            f":x=(w-text_w)/2"
            f":y=(h-text_h)/2"
            f":box=1"
            f":boxcolor=red@0.3"
            f":boxborderw=10"
        )

        run_ffmpeg([
            "-f", "lavfi",
            "-i", f"color=c=black:s={width}x{height}:d={duration}:r=30",
            "-vf", drawtext,
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-t", str(duration),
            out_path,
        ])
        return FxResult(path=out_path, type="keyword_highlight", duration=duration)
    except Exception as e:
        print(f"[FxEngine] 关键词高亮渲染失败: {e}")
        return FxResult(path=None, type="keyword_highlight", duration=duration)
