"""conftest.py — 测试夹具"""
import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

CONFIG_PATH = r"l:/欧兰AI新媒体/09_脚本管理/video_pipeline/config.yaml"


@pytest.fixture
def draft_gen(tmp_path):
    """创建 DraftGenerator，草稿输出到临时目录（不污染真实剪映草稿箱）。"""
    from draft_generator import DraftGenerator
    gen = DraftGenerator(CONFIG_PATH)
    gen.draft_dir = str(tmp_path)
    return gen
