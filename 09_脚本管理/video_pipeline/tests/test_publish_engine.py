"""test_publish_engine.py"""
import os
import sys
import json
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from publish_engine import generate_publish_copy, PublishResult


def test_publish_result_fields():
    """PublishResult 应有 title/description/tags/platform 字段"""
    r = PublishResult(title="test", description="desc", tags=["t1"], platform="抖音")
    assert r.title == "test"
    assert r.tags == ["t1"]


def test_generate_publish_copy_returns_publish_result():
    """generate_publish_copy 应返回 PublishResult"""
    plan = {
        "meta": {"theme": "测试主题"},
        "timeline": [],
        "publish": {"title": "旧标题", "description": "旧描述", "tags": ["旧标签"]},
    }
    result = generate_publish_copy(plan, "抖音")
    assert isinstance(result, PublishResult)
    assert result.platform == "抖音"


def test_generate_publish_copy_without_api_key():
    """无 API Key 时应降级返回 plan 中的 publish 信息"""
    old_key = os.environ.pop("ANTHROPIC_API_KEY", None)
    try:
        plan = {
            "meta": {"theme": "测试主题"},
            "timeline": [],
            "publish": {"title": "降级标题", "description": "降级描述", "tags": ["降级"]},
        }
        result = generate_publish_copy(plan, "抖音")
        assert result.title == "降级标题"
    finally:
        if old_key:
            os.environ["ANTHROPIC_API_KEY"] = old_key
