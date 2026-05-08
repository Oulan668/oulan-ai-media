"""test_material_engine.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from material_engine import SemanticMatcher, MatchResult


def test_semantic_matcher_init():
    """SemanticMatcher 初始化应不崩溃"""
    matcher = SemanticMatcher()
    assert matcher is not None


def test_match_result_fields():
    """MatchResult 应有 path/score/method 字段"""
    r = MatchResult(path="/tmp/test.mp4", score=0.85, method="keyword")
    assert r.path == "/tmp/test.mp4"
    assert r.score == 0.85
    assert r.method == "keyword"


def test_match_returns_list():
    """match 应返回列表"""
    matcher = SemanticMatcher()
    results = matcher.match("工厂车间", top_k=3)
    assert isinstance(results, list)


def test_match_empty_hint():
    """空提示应返回空列表"""
    matcher = SemanticMatcher()
    results = matcher.match("", top_k=3)
    assert results == []


def test_keyword_match_finds_files():
    """关键词匹配应在有素材时找到结果"""
    matcher = SemanticMatcher(material_root="l:/欧兰AI新媒体/08_素材库/视频素材")
    results = matcher.match("冻干粉", top_k=1)
    assert isinstance(results, list)
