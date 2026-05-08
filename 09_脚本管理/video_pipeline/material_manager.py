"""material_manager.py — 视频素材库管理器

扫描素材目录、按关键词匹配B-roll、查找BGM。
"""

import os


class MaterialManager:
    VIDEO_EXTS = (".mp4", ".mov", ".avi", ".mkv")
    AUDIO_EXTS = (".mp3", ".wav", ".aac", ".m4a")

    # 描述关键词 → 素材目录搜索词映射
    KEYWORD_MAP = {
        "冻干粉": ["冻干粉", "产品_冻干粉"],
        "乳化": ["乳化", "工厂_乳化"],
        "灌装": ["灌装", "工厂_灌装"],
        "质检": ["质检", "质检_"],
        "产品": ["产品"],
        "工厂": ["工厂"],
        "实验室": ["实验室"],
        "仓库": ["仓库"],
        "发货": ["发货", "仓库"],
        "团队": ["团队", "口播"],
        "会议": ["会议", "团队"],
    }

    def __init__(self, material_root):
        self.root = material_root
        self._cache = {}

    def scan(self):
        """扫描整个素材库，建立索引缓存。空目录返回空结构，不报错。"""
        self._cache = {
            "口播": [],
            "broll": {},
            "bgm": {},
            "音效": [],
        }

        if not os.path.isdir(self.root):
            return self._cache

        # 扫描口播
        oral_dir = os.path.join(self.root, "口播")
        if os.path.isdir(oral_dir):
            self._cache["口播"] = self._scan_videos(oral_dir)

        # 扫描broll
        broll_dir = os.path.join(self.root, "broll")
        if os.path.isdir(broll_dir):
            for folder_name in os.listdir(broll_dir):
                folder_path = os.path.join(broll_dir, folder_name)
                if os.path.isdir(folder_path):
                    self._cache["broll"][folder_name] = self._scan_videos(folder_path)

        # 扫描bgm
        bgm_dir = os.path.join(self.root, "bgm")
        if os.path.isdir(bgm_dir):
            for folder_name in os.listdir(bgm_dir):
                folder_path = os.path.join(bgm_dir, folder_name)
                if os.path.isdir(folder_path):
                    self._cache["bgm"][folder_name] = self._scan_audios(folder_path)

        # 扫描音效
        sfx_dir = os.path.join(self.root, "音效")
        if os.path.isdir(sfx_dir):
            self._cache["音效"] = self._scan_audios(sfx_dir)

        return self._cache

    def find_oral_material(self, keyword):
        """按关键词找口播素材（文件名包含keyword的视频）"""
        if not self._cache:
            self.scan()
        results = []
        for f in self._cache.get("口播", []):
            if keyword.lower() in os.path.basename(f).lower():
                results.append(f)
        return results

    def find_broll(self, keyword):
        """按关键词找B-roll素材（broll文件夹名包含keyword，返回该文件夹下所有视频）"""
        if not self._cache:
            self.scan()
        results = []
        for folder_name, files in self._cache.get("broll", {}).items():
            if keyword.lower() in folder_name.lower():
                results.extend(files)
        return results

    def find_bgm(self, style_keyword):
        """按风格找BGM（bgm文件夹名包含style_keyword，返回该文件夹下所有音频）"""
        if not self._cache:
            self.scan()
        results = []
        for folder_name, files in self._cache.get("bgm", {}).items():
            if style_keyword.lower() in folder_name.lower():
                results.extend(files)
        return results

    def find_sfx(self, sfx_type):
        """按类型找音效（文件名包含sfx_type的音频）"""
        if not self._cache:
            self.scan()
        results = []
        for f in self._cache.get("音效", []):
            if sfx_type.lower() in os.path.basename(f).lower():
                results.append(f)
        return results

    def match_broll(self, broll_plan):
        """匹配B-roll计划到实际文件。

        接收B-roll计划列表，逐条查找匹配的素材文件。
        返回结果中每个条目增加 matched_file 字段（可能为None）。
        """
        if not self._cache:
            self.scan()

        used_files = set()
        result = []

        for item in broll_plan:
            matched = self._find_best_broll(item.get("description", ""), used_files)
            entry = dict(item)
            entry["matched_file"] = matched
            if matched:
                used_files.add(matched)
            result.append(entry)

        return result

    # ---- 内部方法 ----

    def _extract_keywords(self, description):
        """从描述中提取搜索关键词。"""
        keywords = []
        desc_lower = description.lower()

        for key, search_terms in self.KEYWORD_MAP.items():
            if key in desc_lower:
                keywords.extend(search_terms)

        # 兜底：把描述中非短虚词直接作为关键词
        if not keywords:
            # 简单分词：按空格和标点拆
            for part in description.replace("，", " ").replace(",", " ").replace("、", " ").split():
                part = part.strip()
                if len(part) >= 2:
                    keywords.append(part)

        return keywords

    def _find_best_broll(self, description, used_files):
        """依次按提取的关键词搜索broll，跳过已用文件，返回第一个匹配。"""
        keywords = self._extract_keywords(description)

        for kw in keywords:
            for folder_name, files in self._cache.get("broll", {}).items():
                if kw.lower() in folder_name.lower():
                    for f in files:
                        if f not in used_files:
                            return f
        return None

    def _scan_videos(self, directory):
        """扫描目录下的视频文件，返回完整路径列表。"""
        results = []
        if not os.path.isdir(directory):
            return results
        for fname in sorted(os.listdir(directory)):
            fpath = os.path.join(directory, fname)
            if os.path.isfile(fpath) and fname.lower().endswith(self.VIDEO_EXTS):
                results.append(fpath)
        return results

    def _scan_audios(self, directory):
        """扫描目录下的音频文件，返回完整路径列表。"""
        results = []
        if not os.path.isdir(directory):
            return results
        for fname in sorted(os.listdir(directory)):
            fpath = os.path.join(directory, fname)
            if os.path.isfile(fpath) and fname.lower().endswith(self.AUDIO_EXTS):
                results.append(fpath)
        return results
