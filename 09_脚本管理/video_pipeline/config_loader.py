"""配置文件加载器"""
import os
import yaml


def load_config(config_path=None):
    """加载config.yaml，支持自定义路径"""
    if config_path is None:
        config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_draft_dir(config):
    """获取剪映草稿目录，自动检测"""
    draft_dir = config.get("jianying_draft_dir", "")
    if os.path.isdir(draft_dir):
        return draft_dir
    user_profile = os.environ.get("USERPROFILE", "")
    candidates = [
        os.path.join(user_profile, "AppData", "Local", "JianyingPro",
                      "User Data", "Projects", "com.lveditor.draft"),
        os.path.join(user_profile, "AppData", "Local", "JianyingPro",
                      "User Data", "Projects", "com.lveditor.draft_new"),
    ]
    for c in candidates:
        if os.path.isdir(c):
            return c
    raise FileNotFoundError(
        f"找不到剪映草稿目录。请在config.yaml中设置jianying_draft_dir。"
        f"已检查: {candidates}"
    )


def get_material_root(config):
    """获取素材库根目录"""
    root = config.get("material_root", "")
    if not os.path.isdir(root):
        raise FileNotFoundError(f"素材库目录不存在: {root}")
    return root


def get_api_key(config):
    """从环境变量获取 Claude API Key"""
    import os
    env_name = config.get("ai_brain", {}).get("api_key_env", "ANTHROPIC_API_KEY")
    api_key = os.environ.get(env_name, "")
    if not api_key:
        raise EnvironmentError(
            f"未找到 API Key。请设置环境变量 {env_name}。"
        )
    return api_key
