"""ai_brain.py — AI 决策层

接收用户需求 + 素材库索引，调用 AI 输出结构化剪辑方案 JSON。
支持 Anthropic (Claude) 和 OpenAI 兼容格式 (DeepSeek/通义千问/智谱)。
"""
import os
import json
import yaml

# 自动加载 .env
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
    load_dotenv(_env_path)
except ImportError:
    pass


def build_material_index(material_root):
    """构建素材库索引（目录结构+文件名），作为上下文传给 Claude。"""
    index = {"oral": [], "broll": {}, "bgm": {}, "sfx": []}

    if not os.path.isdir(material_root):
        return index

    oral_dir = os.path.join(material_root, "口播")
    if os.path.isdir(oral_dir):
        index["oral"] = sorted([
            f for f in os.listdir(oral_dir)
            if f.lower().endswith((".mp4", ".mov", ".avi", ".mkv"))
        ])

    broll_dir = os.path.join(material_root, "broll")
    if os.path.isdir(broll_dir):
        for cat in sorted(os.listdir(broll_dir)):
            cat_path = os.path.join(broll_dir, cat)
            if os.path.isdir(cat_path):
                files = sorted([
                    f for f in os.listdir(cat_path)
                    if f.lower().endswith((".mp4", ".mov", ".avi", ".mkv"))
                ])
                if files:
                    index["broll"][cat] = files

    bgm_dir = os.path.join(material_root, "bgm")
    if os.path.isdir(bgm_dir):
        for style in sorted(os.listdir(bgm_dir)):
            style_path = os.path.join(bgm_dir, style)
            if os.path.isdir(style_path):
                files = sorted([
                    f for f in os.listdir(style_path)
                    if f.lower().endswith((".mp3", ".wav", ".aac", ".m4a"))
                ])
                if files:
                    index["bgm"][style] = files

    sfx_dir = os.path.join(material_root, "音效")
    if os.path.isdir(sfx_dir):
        index["sfx"] = sorted([
            f for f in os.listdir(sfx_dir)
            if f.lower().endswith((".mp3", ".wav", ".aac", ".m4a"))
        ])

    return index


def parse_and_validate(raw_json):
    """解析 Claude 返回的 JSON，校验结构完整性。"""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as e:
        raise ValueError(f"Claude 返回的不是合法 JSON: {e}")

    required_top = ["meta", "timeline", "audio", "publish"]
    for field in required_top:
        if field not in data:
            raise ValueError(f"缺少必填字段: {field}")

    meta = data["meta"]
    for field in ["video_type", "theme", "tone", "duration", "platforms"]:
        if field not in meta:
            raise ValueError(f"meta 缺少必填字段: {field}")

    timeline = data["timeline"]
    if not timeline:
        raise ValueError("timeline 不能为空")

    for i, seg in enumerate(timeline):
        for field in ["index", "start", "end", "type", "dialogue", "subtitle_style"]:
            if field not in seg:
                raise ValueError(f"timeline[{i}] 缺少必填字段: {field}")
        if seg["type"] not in ("a_roll", "b_roll"):
            raise ValueError(f"timeline[{i}] type 必须是 a_roll 或 b_roll")

    for i in range(1, len(timeline)):
        prev_end = timeline[i - 1]["end"]
        curr_start = timeline[i]["start"]
        if curr_start > prev_end + 1:
            raise ValueError(
                f"时间线不连续: 段落{timeline[i-1]['index']}结束于{prev_end}秒, "
                f"段落{timeline[i]['index']}开始于{curr_start}秒"
            )

    if "bgm_style" not in data["audio"]:
        raise ValueError("audio 缺少 bgm_style")

    if not data["publish"]:
        raise ValueError("publish 不能为空")

    # 可选字段：fx / sfx
    for i, seg in enumerate(timeline):
        if "fx" in seg and seg["fx"] is not None:
            if not isinstance(seg["fx"], list):
                raise ValueError(f"timeline[{i}].fx 必须是数组")
            for j, fx in enumerate(seg["fx"]):
                if "type" not in fx or "timing" not in fx:
                    raise ValueError(f"timeline[{i}].fx[{j}] 缺少 type 或 timing")

        # 可选字段：sfx
        if "sfx" in seg and seg["sfx"] is not None:
            if not isinstance(seg["sfx"], list):
                raise ValueError(f"timeline[{i}].sfx 必须是数组")
            for j, sfx in enumerate(seg["sfx"]):
                if "type" not in sfx or "timing" not in sfx:
                    raise ValueError(f"timeline[{i}].sfx[{j}] 缺少 type 或 timing")

    # 可选字段：cover
    if "cover" in data and data["cover"] is not None:
        cover = data["cover"]
        if not isinstance(cover, dict):
            raise ValueError("cover 必须是对象")
        if "frame_sec" not in cover or "text" not in cover:
            raise ValueError("cover 缺少 frame_sec 或 text")

    # 可选字段：transitions
    if "transitions" in data and data["transitions"] is not None:
        if not isinstance(data["transitions"], list):
            raise ValueError("transitions 必须是数组")
        for i, tr in enumerate(data["transitions"]):
            if "after_segment" not in tr or "type" not in tr:
                raise ValueError(f"transitions[{i}] 缺少 after_segment 或 type")

    return data


def _call_ai(provider, api_key, base_url, model, system_prompt, user_message,
             max_tokens, temperature):
    """统一 AI 调用接口，支持 anthropic 和 openai 兼容格式（DeepSeek 等）。"""
    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        return response.content[0].text.strip()
    else:
        # OpenAI 兼容（DeepSeek / 通义千问 / 智谱 等）
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url)
        response = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content.strip()


def generate_editing_plan(user_input, config_path=None, transcript=None):
    """主入口：用户需求 → 调用 AI → 返回剪辑方案 JSON

    支持 provider:
        anthropic  — Claude (Anthropic API)
        openai     — OpenAI 兼容格式 (DeepSeek / 通义千问 / 智谱 等)

    参数:
        user_input: 用户需求文字
        config_path: 配置文件路径
        transcript: 可选，转录结果 TranscriptResult
    """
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
    api_key = os.environ.get(env_name, "")
    if not api_key:
        raise OSError(f"未找到 API Key，请设置环境变量 {env_name}")

    material_root = config.get("material_root", "")
    material_index = build_material_index(material_root)

    prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "brain_system.md")
    with open(prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read()

    user_message = f"""## 用户需求

{user_input}"""

    if transcript:
        user_message += f"""

## 视频转录（已自动识别）

语言: {transcript.language}
总时长: {transcript.duration}秒

时间轴台词：
"""
        for seg in transcript.segments:
            user_message += f"  [{seg.start:.1f}s-{seg.end:.1f}s] {seg.text}\n"

    user_message += f"""

## 当前素材库

口播素材：{material_index['oral']}
B-roll素材：{json.dumps(material_index['broll'], ensure_ascii=False)}
BGM素材：{json.dumps(material_index['bgm'], ensure_ascii=False)}
音效素材：{material_index['sfx']}

请根据以上需求和素材库，输出剪辑方案JSON。"""

    raw_text = _call_ai(
        provider=provider,
        api_key=api_key,
        base_url=base_url,
        model=model,
        system_prompt=system_prompt,
        user_message=user_message,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    # 去掉可能的 markdown 代码块包裹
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

    return parse_and_validate(raw_text)
