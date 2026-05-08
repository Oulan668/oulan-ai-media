"""test_script_parser.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from script_parser import parse_project

TEST_PROJECT = r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"

def test_parse_project_returns_dict():
    result = parse_project(TEST_PROJECT)
    assert isinstance(result, dict)

def test_parse_project_has_video_type():
    result = parse_project(TEST_PROJECT)
    assert "video_type" in result
    assert result["video_type"] == "oral"

def test_parse_project_has_timeline():
    result = parse_project(TEST_PROJECT)
    assert "timeline" in result
    assert len(result["timeline"]) > 0

def test_timeline_segments_have_required_fields():
    result = parse_project(TEST_PROJECT)
    for seg in result["timeline"]:
        assert "index" in seg
        assert "start" in seg
        assert "end" in seg
        assert "type" in seg
        assert seg["type"] in ("a_roll", "b_roll")

def test_parse_project_has_broll_table():
    result = parse_project(TEST_PROJECT)
    assert "broll" in result
    assert len(result["broll"]) > 0
    b01 = result["broll"][0]
    assert "id" in b01
    assert "description" in b01

def test_parse_frontmatter():
    result = parse_project(TEST_PROJECT)
    assert result.get("video_type") == "oral"
    assert result.get("duration") == 60 or result.get("duration") == 75

def test_timeline_segments_have_dialogue():
    result = parse_project(TEST_PROJECT)
    a_roll_segs = [s for s in result["timeline"] if s["type"] == "a_roll"]
    assert len(a_roll_segs) > 0
    for seg in a_roll_segs:
        assert "dialogue" in seg
        assert len(seg["dialogue"]) > 0

def test_subtitle_style_detection():
    result = parse_project(TEST_PROJECT)
    first_seg = result["timeline"][0]
    assert first_seg.get("subtitle_style") == "hook"

def test_timeline_has_7_segments():
    result = parse_project(TEST_PROJECT)
    assert len(result["timeline"]) == 7

def test_broll_has_2_entries():
    result = parse_project(TEST_PROJECT)
    assert len(result["broll"]) == 2

def test_broll_fields():
    result = parse_project(TEST_PROJECT)
    b01 = result["broll"][0]
    assert b01["id"] == "B01"
    assert "冻干粉" in b01["description"]
    assert b01["duration"] == 5
    assert b01["insert_at_shot"] == 3

def test_full_script_sections():
    result = parse_project(TEST_PROJECT)
    assert "full_script" in result
    fs = result["full_script"]
    assert "开头钩子" in fs
    assert "正文" in fs
    assert "结尾暴击" in fs
    assert "结尾引导" in fs

def test_video_type_mapping():
    """video_type should be mapped from 口播 to oral"""
    result = parse_project(TEST_PROJECT)
    assert result["video_type"] == "oral"

def test_total_duration():
    result = parse_project(TEST_PROJECT)
    assert result["total_duration"] == 60

def test_title():
    result = parse_project(TEST_PROJECT)
    assert result["title"] == "冻干粉报价差一倍"

def test_platform():
    result = parse_project(TEST_PROJECT)
    assert result["platform"] == "抖音/视频号"

def test_cta_subtitle_style():
    """Last segment should have CTA style"""
    result = parse_project(TEST_PROJECT)
    last_seg = result["timeline"][-1]
    assert last_seg.get("subtitle_style") == "cta"

def test_data_subtitle_style():
    """Segment with data keywords should have data style"""
    result = parse_project(TEST_PROJECT)
    data_segs = [s for s in result["timeline"] if s.get("subtitle_style") == "data"]
    assert len(data_segs) > 0
