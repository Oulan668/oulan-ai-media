"""ffmpeg_utils.py — ffmpeg 工具函数"""
import shutil
import subprocess


def check_ffmpeg():
    """检查 ffmpeg 是否可用"""
    return shutil.which("ffmpeg") is not None


def get_ffmpeg_path():
    """获取 ffmpeg 路径，不可用时抛出 FileNotFoundError"""
    path = shutil.which("ffmpeg")
    if path is None:
        raise FileNotFoundError(
            "未找到 ffmpeg。请安装 ffmpeg 并确保在 PATH 中。\n"
            "下载地址: https://ffmpeg.org/download.html"
        )
    return path


def run_ffmpeg(args, capture_output=False):
    """执行 ffmpeg 命令

    参数:
        args: ffmpeg 参数列表
        capture_output: 是否捕获输出

    返回:
        subprocess.CompletedProcess

    异常:
        FileNotFoundError: ffmpeg 不可用
        subprocess.CalledProcessError: ffmpeg 执行失败
    """
    ffmpeg = get_ffmpeg_path()
    cmd = [ffmpeg, "-y"] + args  # -y 覆盖已存在文件
    return subprocess.run(
        cmd, check=True,
        capture_output=capture_output,
        text=True,
    )
