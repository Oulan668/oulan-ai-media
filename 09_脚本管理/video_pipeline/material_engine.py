"""material_engine.py — 素材理解引擎

职责：语义匹配 B-roll 素材
- 优先使用 CLIP 视觉语义匹配（torch + clip 可选依赖）
- 降级为现有关键词匹配（material_manager.find_broll）
"""
import os
from dataclasses import dataclass


@dataclass
class MatchResult:
    """B-roll 匹配结果"""
    path: str | None
    score: float
    method: str  # "clip" | "keyword" | "none"


class SemanticMatcher:
    """B-roll 语义匹配器"""

    def __init__(self, material_root=None):
        self.material_root = material_root
        self._clip_available = False
        self._model = None
        self._preprocessor = None
        self._index = {}  # {path: embedding}

        # 尝试加载 CLIP
        self._try_init_clip()

    def _try_init_clip(self):
        """尝试初始化 CLIP 模型"""
        try:
            import torch
            import clip
            self._model, self._preprocessor = clip.load("ViT-B/32", device="cpu")
            self._clip_available = True
            print("[MaterialEngine] CLIP 模型加载成功")
        except ImportError:
            print("[MaterialEngine] torch/clip 未安装，降级为关键词匹配")
        except Exception as e:
            print(f"[MaterialEngine] CLIP 加载失败: {e}，降级为关键词匹配")

    def build_index(self, material_root=None):
        """构建 CLIP 索引（素材库更新时调用一次）"""
        root = material_root or self.material_root
        if not root or not os.path.isdir(root):
            return

        if not self._clip_available:
            return

        try:
            import torch
            from PIL import Image

            broll_dir = os.path.join(root, "broll")
            if not os.path.isdir(broll_dir):
                return

            for dirpath, _, filenames in os.walk(broll_dir):
                for fn in filenames:
                    if fn.lower().endswith((".jpg", ".png")):
                        fpath = os.path.join(dirpath, fn)
                        try:
                            image = self._preprocessor(Image.open(fpath)).unsqueeze(0)
                            with torch.no_grad():
                                embedding = self._model.encode_image(image)
                            self._index[fpath] = embedding / embedding.norm(dim=-1, keepdim=True)
                        except Exception:
                            pass

            print(f"[MaterialEngine] CLIP 索引构建完成: {len(self._index)} 个文件")
        except Exception as e:
            print(f"[MaterialEngine] 索引构建失败: {e}")

    def match(self, hint, top_k=1):
        """根据文字描述匹配 B-roll 素材

        参数:
            hint: B-roll 文字描述（如 "工厂车间"）
            top_k: 返回前 N 个结果

        返回:
            list[MatchResult]
        """
        if not hint:
            return []

        if self._clip_available and self._index:
            return self._clip_match(hint, top_k)

        return self._keyword_match(hint, top_k)

    def _clip_match(self, hint, top_k):
        """CLIP 语义匹配"""
        try:
            import torch
            import clip

            text_token = clip.tokenize([hint])
            with torch.no_grad():
                text_embedding = self._model.encode_text(text_token)
            text_embedding = text_embedding / text_embedding.norm(dim=-1, keepdim=True)

            scores = []
            for path, img_emb in self._index.items():
                sim = (text_embedding @ img_emb.T).item()
                scores.append((path, sim))

            scores.sort(key=lambda x: x[1], reverse=True)
            results = []
            for path, score in scores[:top_k]:
                if score >= 0.2:
                    results.append(MatchResult(path=path, score=score, method="clip"))
            return results
        except Exception as e:
            print(f"[MaterialEngine] CLIP 匹配失败: {e}，回退关键词")
            return self._keyword_match(hint, top_k)

    def _keyword_match(self, hint, top_k):
        """关键词匹配（降级方案）"""
        if not self.material_root or not os.path.isdir(self.material_root):
            return []

        broll_dir = os.path.join(self.material_root, "broll")
        if not os.path.isdir(broll_dir):
            return []

        results = []
        for dirpath, _, filenames in os.walk(broll_dir):
            dirname = os.path.basename(dirpath).lower()
            hint_lower = hint.lower()

            for fn in filenames:
                if not fn.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
                    continue
                score = 0.0
                name_lower = os.path.splitext(fn)[0].lower()
                if hint_lower in name_lower:
                    score = 0.9
                elif hint_lower in dirname:
                    score = 0.7
                elif any(c in name_lower for c in hint_lower):
                    score = 0.3

                if score > 0:
                    results.append(MatchResult(
                        path=os.path.join(dirpath, fn),
                        score=score,
                        method="keyword",
                    ))

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]
