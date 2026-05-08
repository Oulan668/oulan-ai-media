"""publish_engine.py — 发布文案引擎

职责：为每个平台生成发布标题/描述/标签
"""
import os
import json
from dataclasses import dataclass


PROMPT_PATH = os.path.join(os.path.dirname(__file__), "prompts", "publish_system.md")


@dataclass
class PublishResult:
    """发布文案结果"""
    title: str
    description: str
    tags: list
    platform: str


def generate_publish_copy(plan, platform, config_path=None):
    """为指定平台生成发布文案

    参数:
        plan: editing_plan 字典
        platform: 目标平台
        config_path: config.yaml 路径（可选）

    返回:
        PublishResult
    """
    # 降级：无 API Key 时直接返回 plan 中的 publish 信息
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    if not has_key:
        return _fallback(plan, platform)

    # 调用 Claude API 生成文案
    try:
        import anthropic

        with open(PROMPT_PATH, "r", encoding="utf-8") as f:
            system = f.read()

        meta = plan.get("meta", {})
        timeline = plan.get("timeline", [])
        dialogues = [seg.get("dialogue", "") for seg in timeline if seg.get("dialogue")]

        user_msg = (
            f"平台: {platform}\n"
            f"主题: {meta.get('theme', '')}\n"
            f"视频类型: {meta.get('video_type', '')}\n"
            f"时长: {meta.get('duration_target', 60)}秒\n"
            f"核心内容:\n" + "\n".join(f"- {d}" for d in dialogues[:7])
        )

        client = anthropic.Anthropic()
        resp = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=system,
            messages=[{"role": "user", "content": user_msg}],
        )

        raw = resp.content[0].text.strip()
        # 去掉可能的 markdown 代码块
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            if raw.endswith("```"):
                raw = raw[:-3]
            raw = raw.strip()

        data = json.loads(raw)
        return PublishResult(
            title=data.get("title", ""),
            description=data.get("description", ""),
            tags=data.get("tags", []),
            platform=platform,
        )
    except Exception as e:
        print(f"[PublishEngine] API 调用失败: {e}，降级")
        return _fallback(plan, platform)


def _fallback(plan, platform):
    """降级：使用 plan 中的 publish 信息"""
    publish = plan.get("publish", {})
    return PublishResult(
        title=publish.get("title", ""),
        description=publish.get("description", ""),
        tags=publish.get("tags", []),
        platform=platform,
    )
