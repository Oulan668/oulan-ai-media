"""test_ai_brain.py"""
import os
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ai_brain import build_material_index, parse_and_validate


MATERIAL_ROOT = r"l:/欧兰AI新媒体/08_素材库/视频素材"


def test_build_material_index_returns_dict():
    """素材索引应返回字典"""
    index = build_material_index(MATERIAL_ROOT)
    assert isinstance(index, dict)
    assert "oral" in index
    assert "broll" in index
    assert "bgm" in index


def test_build_material_index_nonexistent_dir():
    """不存在的目录应返回空结构"""
    index = build_material_index("/nonexistent/path")
    assert index["oral"] == []
    assert index["broll"] == {}


def test_parse_and_validate_valid_json():
    """合法JSON应通过校验"""
    valid = json.dumps({
        "meta": {
            "video_type": "oral",
            "theme": "测试",
            "tone": "测试调性",
            "duration": 60,
            "platforms": ["抖音"]
        },
        "timeline": [
            {"index": 1, "start": 0, "end": 3, "type": "a_roll",
             "dialogue": "测试台词", "subtitle_style": "hook"}
        ],
        "audio": {"bgm_style": "轻节奏", "bgm_volume": 0.25},
        "publish": {"抖音": {"title": "测试", "tags": []}}
    })
    result = parse_and_validate(valid)
    assert result["meta"]["video_type"] == "oral"
    assert len(result["timeline"]) == 1


def test_parse_and_validate_invalid_json():
    """非法JSON应抛出异常"""
    import pytest
    with pytest.raises(ValueError):
        parse_and_validate("not json at all")


def test_parse_and_validate_missing_fields():
    """缺少必填字段应抛出异常"""
    import pytest
    incomplete = json.dumps({"meta": {"video_type": "oral"}})
    with pytest.raises(ValueError):
        parse_and_validate(incomplete)


def test_parse_and_validate_timeline_continuity():
    """时间线不连续应抛出异常"""
    import pytest
    gap = json.dumps({
        "meta": {"video_type": "oral", "theme": "x", "tone": "x",
                 "duration": 60, "platforms": ["抖音"]},
        "timeline": [
            {"index": 1, "start": 0, "end": 3, "type": "a_roll",
             "dialogue": "A", "subtitle_style": "hook"},
            {"index": 2, "start": 10, "end": 15, "type": "a_roll",
             "dialogue": "B", "subtitle_style": "body"}
        ],
        "audio": {"bgm_style": "轻节奏", "bgm_volume": 0.25},
        "publish": {"抖音": {"title": "x", "tags": []}}
    })
    with pytest.raises(ValueError, match="连续"):
        parse_and_validate(gap)


def test_generate_editing_plan_with_api():
    """真实 API 调用测试（需要 ANTHROPIC_API_KEY 环境变量）"""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        import pytest
        pytest.skip("需要 ANTHROPIC_API_KEY 环境变量")

    from ai_brain import generate_editing_plan
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "config.yaml"
    )
    result = generate_editing_plan(
        "帮我做一个冻干粉成本拆解的口播视频，要有数据冲击力，投抖音",
        config_path=config_path,
    )
    assert result["meta"]["video_type"] == "oral"
    assert len(result["timeline"]) >= 3
    assert "抖音" in result["publish"]
