"""test_integration.py — 端到端集成测试"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from config_loader import load_config
from script_parser import parse_project
from material_manager import MaterialManager
from draft_generator import DraftGenerator


TEST_PROJECT = r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
CONFIG_PATH = r"l:/欧兰AI新媒体/09_脚本管理/video_pipeline/config.yaml"


def test_full_pipeline_no_crash():
    """完整流程不应崩溃"""
    config = load_config(CONFIG_PATH)
    parsed = parse_project(TEST_PROJECT)
    assert parsed["video_type"] == "oral"

    gen = DraftGenerator(CONFIG_PATH)
    mgr = MaterialManager(gen.material_root)
    mgr.scan()

    # 即使素材库为空，也不应崩溃
    draft_name = gen.generate(parsed, mgr, draft_name="integration_test")
    assert draft_name


def test_parsed_data_structure():
    """验证解析结果结构完整"""
    parsed = parse_project(TEST_PROJECT)

    # 必需字段
    assert "video_type" in parsed
    assert "timeline" in parsed
    assert "broll" in parsed
    assert "total_duration" in parsed

    # 时间线非空
    assert len(parsed["timeline"]) > 0

    # 每个段有必需字段
    for seg in parsed["timeline"]:
        assert "index" in seg
        assert "start" in seg
        assert "end" in seg
        assert "type" in seg
        assert seg["type"] in ("a_roll", "b_roll")

    # 时间线连续（后一个start >= 前一个start）
    for i in range(1, len(parsed["timeline"])):
        assert parsed["timeline"][i]["start"] >= parsed["timeline"][i-1]["start"]


def test_material_manager_graceful_degradation():
    """素材管理器在素材库为空时应优雅降级"""
    empty_dir = "/tmp/nonexistent_material_dir_test"
    mgr = MaterialManager(empty_dir)
    index = mgr.scan()
    assert index["口播"] == []
    assert index["broll"] == {}

    # 匹配也应返回空但不报错
    result = mgr.match_broll([{"id": "B01", "description": "测试", "duration": 5}])
    assert len(result) == 1
    assert result[0]["matched_file"] is None
