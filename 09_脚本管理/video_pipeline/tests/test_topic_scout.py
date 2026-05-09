"""test_topic_scout.py"""
import os
import sys
import json
import pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from topic_scout import load_crawl_data, load_customer_profiles


def test_load_crawl_data_returns_dict():
    result = load_crawl_data(date_str="99999999")
    assert isinstance(result, dict)


def test_load_crawl_data_missing_returns_empty():
    result = load_crawl_data(date_str="99999999", crawl_dir="/nonexistent")
    assert result["total"] == 0
    assert result["items"] == []


def test_load_crawl_data_finds_existing():
    """应该能找到已有的爬虫数据"""
    result = load_crawl_data(date_str="20260508")
    assert result["total"] > 0
    assert len(result["items"]) > 0


def test_load_crawl_data_item_fields():
    """爬虫数据条目应有 title/url/source"""
    result = load_crawl_data(date_str="20260508")
    item = result["items"][0]
    assert "title" in item
    assert "url" in item
    assert "source" in item


def test_load_customer_profiles_returns_string():
    profiles = load_customer_profiles()
    assert isinstance(profiles, str)
    assert len(profiles) > 100


def test_load_customer_profiles_contains_keywords():
    profiles = load_customer_profiles()
    assert "品牌方" in profiles or "客户" in profiles
