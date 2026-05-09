"""topic_scout.py — 热点爬取 + AI 选题

读取行业热点数据 + 客户画像，调用 AI 生成 B 端获客选题卡片。
"""
import os
import json
import sys
from datetime import datetime


def load_crawl_data(date_str=None, crawl_dir=None):
    """加载爬虫 JSON 数据。

    参数:
        date_str: 日期字符串 "20260509"，默认今天
        crawl_dir: 爬虫输出目录，默认 "03_创作区"

    返回:
        dict: {"total": int, "items": [{"title", "url", "source", "summary"}]}
    """
    if crawl_dir is None:
        # 相对于项目根目录
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        crawl_dir = os.path.join(project_root, "03_创作区")

    if date_str is None:
        date_str = datetime.now().strftime("%Y%m%d")

    # 尝试精确匹配，再尝试最近的文件
    candidates = [
        os.path.join(crawl_dir, f"crawl_{date_str}.json"),
    ]

    # 如果精确匹配失败，找最近的
    if not any(os.path.isfile(c) for c in candidates):
        if os.path.isdir(crawl_dir):
            files = sorted(
                [f for f in os.listdir(crawl_dir) if f.startswith("crawl_") and f.endswith(".json")],
                reverse=True,
            )
            if files:
                candidates = [os.path.join(crawl_dir, files[0])]

    for path in candidates:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)

    return {"total": 0, "items": []}


def load_customer_profiles(profiles_dir=None):
    """加载客户画像文本。

    返回:
        str: 客户画像全文
    """
    if profiles_dir is None:
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        profiles_dir = os.path.join(project_root, "05_品牌知识库", "客户画像")

    content_parts = []
    for fname in ["欧兰精准目标客户画像-必读文档.md", "客户画像分析.md"]:
        path = os.path.join(profiles_dir, fname)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                content_parts.append(f.read())

    return "\n\n---\n\n".join(content_parts)


def generate_topics(crawl_data, customer_profiles, config_path=None):
    """调用 AI 分析热点，生成选题卡片。

    参数:
        crawl_data: load_crawl_data() 的返回值
        customer_profiles: load_customer_profiles() 的返回值
        config_path: config.yaml 路径

    返回:
        list[dict]: 选题卡片列表
    """
    from ai_brain import _call_ai
    import yaml

    if config_path is None:
        config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    ai_config = config.get("ai_brain", {})
    provider = ai_config.get("provider", "anthropic")
    model = ai_config.get("model", "claude-sonnet-4-6")
    base_url = ai_config.get("base_url", "")
    max_tokens = ai_config.get("max_tokens", 4096)
    temperature = ai_config.get("temperature", 0.3)
    env_name = ai_config.get("api_key_env", "ANTHROPIC_API_KEY")

    import os as _os
    # 自动加载 .env
    try:
        from dotenv import load_dotenv
        _env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
        load_dotenv(_env_path)
    except ImportError:
        pass

    api_key = _os.environ.get(env_name, "")
    if not api_key:
        raise OSError(f"未找到 API Key，请设置环境变量 {env_name}")

    # 读取选题 prompt
    prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "topic_scout.md")
    if os.path.isfile(prompt_path):
        with open(prompt_path, "r", encoding="utf-8") as f:
            system_prompt = f.read()
    else:
        system_prompt = _default_system_prompt()

    # 构造热点摘要（只取前 50 条，避免 token 过多）
    items = crawl_data.get("items", [])[:50]
    hot_items_text = "\n".join(
        f"- [{item.get('source', '')}] {item.get('title', '')}"
        for item in items
    )

    user_message = f"""## 今日行业热点（来自爬虫）

{hot_items_text}

## 目标客户画像

{customer_profiles[:3000]}

请根据以上热点和客户画像，输出 5 个选题卡片 JSON。"""

    raw_text = _call_ai(
        provider=provider, api_key=api_key, base_url=base_url,
        model=model, system_prompt=system_prompt, user_message=user_message,
        max_tokens=max_tokens, temperature=temperature,
    )

    # 去掉 markdown 代码块
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        json_lines = []
        in_block = False
        for line in lines:
            if line.strip().startswith("```"):
                in_block = not in_block
                continue
            if in_block:
                json_lines.append(line)
        raw_text = "\n".join(json_lines)

    data = json.loads(raw_text)
    return data.get("topics", data) if isinstance(data, dict) else data


def _default_system_prompt():
    return """你是一个顶级短视频营销大师，专做 B 端获客内容（化妆品代工行业）。

你的任务：根据今日行业热点和客户画像，生成 5 个 Teddy 口播选题。

要求：
1. 每个选题必须关联一个热点事件
2. 每个选题必须命中一个客户类型的痛点
3. 标题要有冲击力，用反差/数字/疑问句
4. 不画饼，不说风口红利
5. 只输出 JSON

输出格式：
```json
{
  "topics": [
    {
      "title": "选题标题",
      "angle": "切入角度",
      "target_customer": "客户类型(A-E)",
      "pain_point": "关联痛点",
      "outline": ["hook段", "body段要点", "cta段"],
      "hot_source": "关联热点"
    }
  ]
}
```"""


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="热点爬取 + AI 选题")
    parser.add_argument("--date", default=None, help="日期 YYYYMMDD，默认今天")
    parser.add_argument("--config", default=None, help="config.yaml 路径")
    args = parser.parse_args()

    print("[1/3] 加载爬虫数据...")
    crawl = load_crawl_data(args.date)
    print(f"  共 {crawl['total']} 条热点")

    print("[2/3] 加载客户画像...")
    profiles = load_customer_profiles()
    print(f"  已加载 {len(profiles)} 字")

    print("[3/3] AI 选题中...")
    topics = generate_topics(crawl, profiles, args.config)

    print(f"\n生成 {len(topics)} 个选题：")
    print("-" * 50)
    for i, t in enumerate(topics, 1):
        print(f"\n{i}. {t.get('title', 'N/A')}")
        print(f"   角度: {t.get('angle', 'N/A')}")
        print(f"   客户: {t.get('target_customer', 'N/A')}")
        print(f"   痛点: {t.get('pain_point', 'N/A')}")
        print(f"   热点: {t.get('hot_source', 'N/A')}")

    # 保存
    output_dir = os.path.join(os.path.dirname(__file__), "output")
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(output_dir, f"topics_{ts}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"topics": topics}, f, ensure_ascii=False, indent=2)
    print(f"\n已保存: {out_path}")
