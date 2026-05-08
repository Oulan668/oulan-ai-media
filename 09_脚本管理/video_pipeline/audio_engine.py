"""audio_engine.py — 音频引擎

职责：BGM处理（裁切/淡入淡出/音量标准化）、音效叠加、响度标准化
"""
import os
import tempfile
from dataclasses import dataclass

from ffmpeg_utils import check_ffmpeg, run_ffmpeg


@dataclass
class AudioResult:
    """音频处理结果"""
    path: str | None
    volume: float
    fade_in: int
    fade_out: int


def process_bgm(bgm_path, duration, fade_in=2, fade_out=3, volume=0.25):
    """处理 BGM：裁切 + 淡入淡出 + 音量调节

    参数:
        bgm_path: BGM 文件路径
        duration: 目标时长（秒）
        fade_in: 淡入时长（秒）
        fade_out: 淡出时长（秒）
        volume: 音量系数 (0.0-1.0)

    返回:
        AudioResult，path 为 None 表示处理失败
    """
    if not bgm_path or not os.path.isfile(bgm_path):
        return AudioResult(path=None, volume=volume, fade_in=fade_in, fade_out=fade_out)

    if not check_ffmpeg():
        return AudioResult(path=bgm_path, volume=volume, fade_in=fade_in, fade_out=fade_out)

    try:
        out_path = os.path.join(tempfile.gettempdir(), "pipeline_bgm_processed.mp3")
        total = duration + 10

        filters = []
        filters.append(f"afade=t=in:st=0:d={fade_in}")
        filters.append(f"afade=t=out:st={total - fade_out}:d={fade_out}")
        filters.append(f"volume={volume}")

        run_ffmpeg([
            "-i", bgm_path,
            "-t", str(total),
            "-af", ",".join(filters),
            "-c:a", "libmp3lame",
            "-q:a", "4",
            out_path,
        ])
        return AudioResult(path=out_path, volume=volume, fade_in=fade_in, fade_out=fade_out)
    except Exception as e:
        print(f"[AudioEngine] BGM处理失败: {e}")
        return AudioResult(path=bgm_path, volume=volume, fade_in=fade_in, fade_out=fade_out)


def overlay_sfx(base_audio, sfx_path, timing_s):
    """在指定时间点叠加音效

    参数:
        base_audio: 基础音频路径
        sfx_path: 音效文件路径
        timing_s: 叠加时间点（秒）

    返回:
        str: 输出文件路径，失败返回 base_audio
    """
    if not check_ffmpeg() or not os.path.isfile(sfx_path):
        return base_audio

    try:
        out_path = os.path.join(tempfile.gettempdir(), "pipeline_sfx_overlay.mp3")
        run_ffmpeg([
            "-i", base_audio,
            "-i", sfx_path,
            "-filter_complex",
            f"[1]adelay={int(timing_s * 1000)}|{int(timing_s * 1000)}[sfx];[0][sfx]amix=inputs=2:duration=first",
            "-c:a", "libmp3lame",
            out_path,
        ])
        return out_path
    except Exception as e:
        print(f"[AudioEngine] 音效叠加失败: {e}")
        return base_audio


def normalize_loudness(audio_path, target_lufs=-14):
    """响度标准化

    参数:
        audio_path: 音频文件路径
        target_lufs: 目标响度（LUFS），默认 -14 适合手机外放

    返回:
        str: 输出文件路径，失败返回原路径
    """
    if not check_ffmpeg():
        return audio_path

    try:
        out_path = os.path.join(tempfile.gettempdir(), "pipeline_normalized.mp3")
        run_ffmpeg([
            "-i", audio_path,
            "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
            "-c:a", "libmp3lame",
            out_path,
        ])
        return out_path
    except Exception as e:
        print(f"[AudioEngine] 响度标准化失败: {e}")
        return audio_path
