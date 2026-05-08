"""test_material_manager.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from material_manager import MaterialManager

MATERIAL_ROOT = r"l:/欧兰AI新媒体/08_素材库/视频素材"

def test_scan_returns_dict():
    mgr = MaterialManager(MATERIAL_ROOT)
    result = mgr.scan()
    assert isinstance(result, dict)

def test_find_oral_materials():
    mgr = MaterialManager(MATERIAL_ROOT)
    result = mgr.find_oral_material("冻干粉")
    assert isinstance(result, list)

def test_find_broll_by_keyword():
    mgr = MaterialManager(MATERIAL_ROOT)
    result = mgr.find_broll("工厂")
    assert isinstance(result, list)

def test_find_bgm():
    mgr = MaterialManager(MATERIAL_ROOT)
    result = mgr.find_bgm("轻节奏")
    assert isinstance(result, list)

def test_match_broll_to_timeline():
    mgr = MaterialManager(MATERIAL_ROOT)
    broll_plan = [
        {"id": "B01", "description": "冻干粉产品对比", "duration": 5, "insert_at_shot": 3},
        {"id": "B02", "description": "客户聊天截图", "duration": 4, "insert_at_shot": 2},
    ]
    result = mgr.match_broll(broll_plan)
    assert isinstance(result, list)
    assert len(result) == len(broll_plan)
    for item in result:
        assert "id" in item
        assert "matched_file" in item  # 可能为None
        assert "duration" in item

def test_empty_material_root_handled_gracefully():
    mgr = MaterialManager("/nonexistent/path")
    result = mgr.scan()
    assert isinstance(result, dict)
