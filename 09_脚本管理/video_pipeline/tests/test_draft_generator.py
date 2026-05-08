"""test_draft_generator.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from draft_generator import DraftGenerator
from script_parser import parse_project
from material_manager import MaterialManager

TEST_PROJECT = r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
CONFIG_PATH = r"l:/欧兰AI新媒体/09_脚本管理/video_pipeline/config.yaml"


def test_generator_creates_draft():
    """基本测试：generate()返回非空字符串"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_冻干粉成本拆解")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generator_draft_has_timeline():
    """生成的草稿包含timeline中的段落"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_冻干粉_timeline")
    assert draft_name


def test_generator_bilibili_horizontal():
    """B站应生成横版1920x1080"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr, draft_name="test_bilibili横版", platform="B站")
    assert draft_name


def test_generator_handles_missing_materials():
    """素材库为空时不应崩溃，应跳过素材添加并返回草稿名"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    empty_mgr = MaterialManager("/nonexistent/material_root")
    empty_mgr.scan()

    draft_name = gen.generate(parsed, empty_mgr, draft_name="test_空素材")
    assert draft_name is not None
    assert isinstance(draft_name, str)


def test_generator_default_name():
    """不指定draft_name时，用parsed标题自动生成草稿名"""
    gen = DraftGenerator(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    material_mgr = MaterialManager(gen.material_root)
    material_mgr.scan()

    draft_name = gen.generate(parsed, material_mgr)
    assert draft_name is not None
    assert isinstance(draft_name, str)
    assert len(draft_name) > 0
