"""
draft_generator.py — 剪映草稿生成器

根据解析后的剪辑指令和素材匹配结果，调用pyJianYingDraft生成剪映专业版草稿文件。
"""

import os
import yaml
from pyJianYingDraft import (
    DraftFolder, Timerange, SEC, tim,
    VideoSegment, AudioSegment, TextSegment,
    TrackType, FontType, ClipSettings, MaskType, KeyframeProperty,
    TextStyle, TextBorder, TextBackground,
)
from pyJianYingDraft.metadata import TextIntro


class DraftGenerator:
    """剪映草稿生成器"""

    # 常量
    MAX_SUBTITLE_CHARS = 14          # 超过此字数自动断行
    BROLL_MAX_DURATION = 5           # B-roll 最大时长（秒）
    BGM_TAIL_SECONDS = 10            # BGM 比视频多出的尾部时长
    BROLL_BLUR = 0.0625              # B-roll 背景模糊系数 (1/16)

    # 平台 → (width, height)
    PLATFORM_SIZES = {
        "抖音": (1080, 1920),
        "视频号": (1080, 1920),
        "快手": (1080, 1920),
        "B站": (1920, 1080),
        "bilibili": (1920, 1080),
        "小红书": (1080, 1440),
    }

    def __init__(self, config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        self.draft_dir = self.config.get("jianying_draft_dir", "")
        if not os.path.isdir(self.draft_dir):
            os.makedirs(self.draft_dir, exist_ok=True)

        self.material_root = self.config.get("material_root", "")
        self.fps = self.config.get("defaults", {}).get("fps", 30)
        self.subtitle_styles = self.config.get("subtitle_styles", {})
        self.bgm_presets = self.config.get("bgm_presets", {})
        self.transition_config = self.config.get("transition", {})

        defaults = self.config.get("defaults", {})
        self.default_vertical = (
            defaults.get("vertical", {}).get("width", 1080),
            defaults.get("vertical", {}).get("height", 1920),
        )
        self.default_horizontal = (
            defaults.get("horizontal", {}).get("width", 1920),
            defaults.get("horizontal", {}).get("height", 1080),
        )

    def generate(self, parsed_data, material_mgr, draft_name=None, platform=None):
        """
        生成剪映草稿文件。

        参数:
            parsed_data: script_parser.parse_project() 的返回值
            material_mgr: MaterialManager 实例（已scan）
            draft_name: 草稿名称，默认用parsed_data['title']
            platform: 平台名称，默认用parsed_data['platform']

        返回:
            str: 草稿名称
        """
        # 1. 确定名称和平台
        if draft_name is None:
            draft_name = parsed_data.get("title", "untitled")

        if platform is None:
            platform = parsed_data.get("platform", "抖音")

        # 清理草稿名称（去掉不适合文件名的字符）
        draft_name = "".join(c for c in draft_name if c not in r'\/:*?"<>|')

        # 2. 确定尺寸
        width, height = self.PLATFORM_SIZES.get(platform, self.default_vertical)

        # 3. 创建草稿
        folder = DraftFolder(self.draft_dir)
        script = folder.create_draft(
            draft_name, width=width, height=height, fps=self.fps, allow_replace=True
        )

        # 4. 添加轨道
        script.add_track(TrackType.video, "main_video")
        script.add_track(TrackType.video, "broll_video", relative_index=1)
        script.add_track(TrackType.text, "subtitle")
        script.add_track(TrackType.audio, "bgm")

        # 5. 添加A-roll视频片段 + 字幕
        timeline = parsed_data.get("timeline", [])

        # 口播素材只找一次
        oral_files = material_mgr.find_oral_material(parsed_data.get("title", ""))
        if not oral_files:
            oral_files = material_mgr.find_oral_material("")
        oral_path = oral_files[0] if oral_files else None

        if not oral_path:
            print(f"[DraftGenerator] ⚠ 未找到口播素材，草稿将不含视频内容。"
                  f"请将口播视频放入素材库的「口播」目录。")

        a_roll_segs = []
        for seg in timeline:
            if seg.get("type") != "a_roll":
                continue

            start_s = seg["start"]
            end_s = seg["end"]
            duration_s = end_s - start_s
            if duration_s <= 0:
                continue

            tr = Timerange(start=int(start_s * SEC), duration=int(duration_s * SEC))
            src_tr = Timerange(start=int(start_s * SEC), duration=int(duration_s * SEC))

            if oral_path:
                try:
                    video_seg = VideoSegment(oral_path, target_timerange=tr, source_timerange=src_tr)

                    # 片段间自动加转场（第一个片段除外）
                    if a_roll_segs:
                        from pyJianYingDraft import TransitionType
                        trans_type_str = self.transition_config.get("type", "淡化")
                        trans_dur = self.transition_config.get("duration_ms", 300)
                        trans_enum = getattr(TransitionType, trans_type_str, None)
                        if trans_enum:
                            video_seg.add_transition(trans_enum, duration=tim(f"{trans_dur}ms"))

                    script.add_segment(video_seg, "main_video")
                    a_roll_segs.append(seg)
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] 口播素材加载失败，跳过: {oral_path} ({e})")

            # 添加字幕
            dialogue = seg.get("dialogue", "")
            if dialogue:
                # 长句自动断行
                if len(dialogue) > self.MAX_SUBTITLE_CHARS and "\n" not in dialogue:
                    mid = len(dialogue) // 2
                    dialogue = dialogue[:mid] + "\n" + dialogue[mid:]

                style_name = seg.get("subtitle_style", "body")
                text_seg = self._make_text_segment(dialogue, tr, style_name)
                if text_seg:
                    script.add_segment(text_seg, "subtitle")

        # 6. 添加B-roll副轨
        broll_plan = parsed_data.get("broll", [])
        if broll_plan:
            broll_matched = material_mgr.match_broll(broll_plan)
            for item in broll_matched:
                matched_file = item.get("matched_file")
                if not matched_file:
                    desc = item.get("description", "")
                    print(f"[DraftGenerator] B-roll无匹配素材，跳过: {desc}")
                    continue

                insert_shot = item.get("insert_at_shot", 0)
                b_dur_s = item.get("duration", 3)

                # 找到对应镜号的a_roll段落作为插入点
                anchor_seg = self._find_segment_by_shot(timeline, insert_shot)
                if anchor_seg:
                    b_start = anchor_seg["start"]
                else:
                    b_start = 0

                tr = Timerange(start=int(b_start * SEC), duration=int(b_dur_s * SEC))
                try:
                    broll_seg = VideoSegment(matched_file, target_timerange=tr)
                    broll_seg.add_background_filling("blur", blur=self.BROLL_BLUR)
                    script.add_segment(broll_seg, "broll_video")
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] B-roll素材加载失败，跳过: {matched_file} ({e})")

        # 7. 添加BGM
        video_type = parsed_data.get("video_type", "oral")
        bgm_file = self._find_bgm_file(video_type, material_mgr)
        if bgm_file:
            try:
                total_dur = parsed_data.get("total_duration", 60)
                bgm_volume = self.config.get("audio", {}).get("bgm_volume", 0.25)
                bgm_tr = Timerange(start=0, duration=int((total_dur + self.BGM_TAIL_SECONDS) * SEC))
                bgm_seg = AudioSegment(bgm_file, target_timerange=bgm_tr, volume=bgm_volume)
                script.add_segment(bgm_seg, "bgm")
            except (ValueError, FileNotFoundError) as e:
                print(f"[DraftGenerator] BGM加载失败，跳过: {bgm_file} ({e})")
        else:
            print(f"[DraftGenerator] BGM未找到，类型={video_type}，跳过BGM")

        # 8. 保存
        script.save()
        print(f"[DraftGenerator] 草稿已生成: {draft_name}")
        return draft_name

    def generate_from_plan(self, plan, material_mgr, draft_name=None, platform=None):
        """
        从 editing_plan JSON 生成剪映草稿。

        参数:
            plan: ai_brain.parse_and_validate() 返回的剪辑方案字典
            material_mgr: MaterialManager 实例（已scan）
            draft_name: 草稿名称，默认用 plan['meta']['theme']
            platform: 平台名称，默认用 plan['meta']['platforms'][0]

        返回:
            str: 草稿名称
        """
        meta = plan.get("meta", {})

        # 1. 确定名称和平台
        if draft_name is None:
            draft_name = meta.get("theme", "untitled")
        if platform is None:
            platforms = meta.get("platforms", ["抖音"])
            platform = platforms[0] if platforms else "抖音"

        # 清理草稿名称
        draft_name = "".join(c for c in draft_name if c not in r'\/:*?"<>|')

        # 2. 确定尺寸
        width, height = self.PLATFORM_SIZES.get(platform, self.default_vertical)

        # 3. 创建草稿
        folder = DraftFolder(self.draft_dir)
        script = folder.create_draft(
            draft_name, width=width, height=height, fps=self.fps, allow_replace=True
        )

        # 4. 添加轨道
        script.add_track(TrackType.video, "main_video")
        script.add_track(TrackType.video, "broll_video", relative_index=1)
        script.add_track(TrackType.text, "subtitle")
        script.add_track(TrackType.audio, "bgm")
        script.add_track(TrackType.audio, "sfx")

        # 5. 口播素材只找一次
        timeline = plan.get("timeline", [])
        oral_files = material_mgr.find_oral_material(meta.get("theme", ""))
        if not oral_files:
            oral_files = material_mgr.find_oral_material("")
        oral_path = oral_files[0] if oral_files else None

        if not oral_path:
            print(f"[DraftGenerator] ⚠ 未找到口播素材，草稿将不含视频内容。"
                  f"请将口播视频放入素材库的「口播」目录。")

        # 读取 plan 级别的转场配置（优先于 config 默认值）
        plan_transitions = {tr["after_segment"]: tr for tr in plan.get("transitions", [])}

        # 6. 添加A-roll视频片段 + 字幕
        a_roll_segs = []
        for seg in timeline:
            # 兼容 AI Brain 可能输出 "roll" 或 "a_roll"
            if seg.get("type") not in ("a_roll", "roll"):
                continue

            start_s = seg["start"]
            end_s = seg["end"]
            duration_s = end_s - start_s
            if duration_s <= 0:
                continue

            tr = Timerange(start=int(start_s * SEC), duration=int(duration_s * SEC))
            src_tr = Timerange(start=int(start_s * SEC), duration=int(duration_s * SEC))

            if oral_path:
                try:
                    video_seg = VideoSegment(oral_path, target_timerange=tr, source_timerange=src_tr)

                    # 片段间转场：优先用 plan 的 transitions，否则用 config 默认
                    if a_roll_segs:
                        from pyJianYingDraft import TransitionType
                        prev_index = a_roll_segs[-1]["index"]
                        plan_trans = plan_transitions.get(prev_index)
                        if plan_trans:
                            trans_type_str = plan_trans.get("type", "淡化")
                            trans_dur = plan_trans.get("duration_ms", 300)
                        else:
                            trans_type_str = self.transition_config.get("type", "淡化")
                            trans_dur = self.transition_config.get("duration_ms", 300)
                        trans_enum = getattr(TransitionType, trans_type_str, None)
                        if trans_enum:
                            video_seg.add_transition(trans_enum, duration=tim(f"{trans_dur}ms"))

                    script.add_segment(video_seg, "main_video")
                    a_roll_segs.append(seg)
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] 口播素材加载失败，跳过: {oral_path} ({e})")

            # 添加字幕
            dialogue = seg.get("dialogue", "")
            if dialogue:
                # 长句自动断行
                if len(dialogue) > self.MAX_SUBTITLE_CHARS and "\n" not in dialogue:
                    mid = len(dialogue) // 2
                    dialogue = dialogue[:mid] + "\n" + dialogue[mid:]

                style_name = seg.get("subtitle_style", "body")
                text_seg = self._make_text_segment(dialogue, tr, style_name)
                if text_seg:
                    # 应用 fx 文字动画
                    self._apply_fx(text_seg, seg.get("fx", []))
                    script.add_segment(text_seg, "subtitle")

            # 处理 inline broll_hint
            broll_hint = seg.get("broll_hint")
            if broll_hint:
                broll_files = material_mgr.find_broll(broll_hint)
                if broll_files:
                    b_dur_s = min(duration_s, self.BROLL_MAX_DURATION)
                    b_tr = Timerange(start=int(start_s * SEC), duration=int(b_dur_s * SEC))
                    try:
                        broll_seg = VideoSegment(broll_files[0], target_timerange=b_tr)
                        broll_seg.add_background_filling("blur", blur=self.BROLL_BLUR)
                        script.add_segment(broll_seg, "broll_video")
                    except (ValueError, FileNotFoundError) as e:
                        print(f"[DraftGenerator] B-roll素材加载失败，跳过: {broll_hint} ({e})")
                else:
                    print(f"[DraftGenerator] B-roll无匹配素材，跳过: {broll_hint}")

            # 处理 sfx 音效
            for sfx_inst in seg.get("sfx", []):
                sfx_type = sfx_inst.get("type", "")
                sfx_timing = sfx_inst.get("timing", start_s)
                if not sfx_type:
                    continue
                sfx_files = material_mgr.find_sfx(sfx_type)
                if sfx_files:
                    sfx_dur = 1  # 音效默认 1 秒
                    sfx_tr = Timerange(start=int(sfx_timing * SEC), duration=int(sfx_dur * SEC))
                    try:
                        sfx_seg = AudioSegment(sfx_files[0], target_timerange=sfx_tr, volume=0.8)
                        script.add_segment(sfx_seg, "sfx")
                    except (ValueError, FileNotFoundError) as e:
                        print(f"[DraftGenerator] 音效加载失败，跳过: {sfx_type} ({e})")
                else:
                    print(f"[DraftGenerator] 音效未找到: {sfx_type}")

        # 7. 添加BGM
        audio_plan = plan.get("audio", {})
        bgm_style = audio_plan.get("bgm_style", "轻节奏")
        bgm_volume = audio_plan.get("bgm_volume", 0.25)

        bgm_file = self._find_bgm_file_by_style(bgm_style, material_mgr)
        if bgm_file:
            try:
                total_dur = max(seg["end"] for seg in timeline) if timeline else 60
                bgm_tr = Timerange(start=0, duration=int((total_dur + self.BGM_TAIL_SECONDS) * SEC))
                bgm_seg = AudioSegment(bgm_file, target_timerange=bgm_tr, volume=bgm_volume)
                script.add_segment(bgm_seg, "bgm")
            except (ValueError, FileNotFoundError) as e:
                print(f"[DraftGenerator] BGM加载失败，跳过: {bgm_file} ({e})")
        else:
            print(f"[DraftGenerator] BGM未找到，风格={bgm_style}，跳过BGM")

        # 8. 保存
        script.save()
        print(f"[DraftGenerator] 草稿已生成: {draft_name}")
        return draft_name

    # ---- PIP 幻灯片模式常量 ----
    PIP_START_SECONDS = 10        # 前 N 秒全屏口播，之后切换 PIP
    PIP_TRANSITION_SECONDS = 1    # 缩放过渡时长（秒）
    PIP_SCALE = 0.25              # PIP 缩放比例
    PIP_X = -0.65                 # PIP 水平位置（负=左，单位=半画布宽）
    PIP_Y = -0.65                 # PIP 垂直位置（负=下，单位=半画布高）
    PIP_MASK_SIZE = 0.9           # 圆形蒙版大小（占素材高度比例）
    PIP_MASK_FEATHER = 5.0        # 蒙版羽化

    def generate_with_slides(self, plan, material_mgr, slide_images, draft_name=None, platform=None):
        """
        从 editing_plan + 幻灯片截图生成剪映草稿（画中画模式）。

        视频结构：
          前 10 秒：人物全屏口播
          10 秒后：人物缩小到左下角圆形 PIP，主屏展示 PPT 幻灯片

        参数:
            plan: editing_plan 字典
            material_mgr: MaterialManager 实例（已 scan）
            slide_images: list[SlideImage]（来自 slide_generator.render_slides）
            draft_name: 草稿名称
            platform: 平台名称

        返回:
            str: 草稿名称
        """
        meta = plan.get("meta", {})

        # 1. 确定名称和平台
        if draft_name is None:
            draft_name = meta.get("theme", "untitled")
        if platform is None:
            platforms = meta.get("platforms", ["抖音"])
            platform = platforms[0] if platforms else "抖音"
        draft_name = "".join(c for c in draft_name if c not in r'\/:*?"<>|')

        # 2. 确定尺寸
        width, height = self.PLATFORM_SIZES.get(platform, self.default_vertical)

        # 3. 创建草稿
        folder = DraftFolder(self.draft_dir)
        script = folder.create_draft(
            draft_name, width=width, height=height, fps=self.fps, allow_replace=True
        )

        # 4. 添加轨道（slides 在底层，main_video 在上层）
        script.add_track(TrackType.video, "slides_video")
        script.add_track(TrackType.video, "main_video", relative_index=1)
        script.add_track(TrackType.video, "broll_video", relative_index=2)
        script.add_track(TrackType.text, "subtitle")
        script.add_track(TrackType.audio, "bgm")
        script.add_track(TrackType.audio, "sfx")

        # 5. 添加幻灯片背景（每张图片对应一段时长）
        timeline = plan.get("timeline", [])
        for slide in slide_images:
            if not os.path.isfile(slide.path):
                print(f"[DraftGenerator] 幻灯片文件不存在，跳过: {slide.path}")
                continue
            seg = self._find_segment_by_shot(timeline, slide.index)
            if seg:
                slide_tr = Timerange(start=int(seg["start"] * SEC),
                                     duration=int((seg["end"] - seg["start"]) * SEC))
            else:
                slide_tr = Timerange(start=int(slide.index * SEC),
                                     duration=int(slide.duration * SEC))
            try:
                slide_seg = VideoSegment(slide.path, target_timerange=slide_tr)
                script.add_segment(slide_seg, "slides_video")
            except (ValueError, FileNotFoundError) as e:
                print(f"[DraftGenerator] 幻灯片加载失败，跳过: {slide.path} ({e})")

        # 6. 口播素材
        oral_files = material_mgr.find_oral_material(meta.get("theme", ""))
        if not oral_files:
            oral_files = material_mgr.find_oral_material("")
        oral_path = oral_files[0] if oral_files else None

        if not oral_path:
            print(f"[DraftGenerator] ⚠ 未找到口播素材，草稿将只含幻灯片。"
                  f"请将口播视频放入素材库的「口播」目录。")

        total_duration = max(seg["end"] for seg in timeline) if timeline else 60

        if oral_path:
            # 段 1：全屏口播（0 → PIP_START_SECONDS）
            if total_duration > self.PIP_START_SECONDS:
                fs_dur = self.PIP_START_SECONDS
                fs_tr = Timerange(start=0, duration=int(fs_dur * SEC))
                fs_src = Timerange(start=0, duration=int(fs_dur * SEC))
                try:
                    fs_seg = VideoSegment(oral_path, target_timerange=fs_tr, source_timerange=fs_src)
                    script.add_segment(fs_seg, "main_video")
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] 口播全屏段加载失败: {e}")

                # 段 2：PIP 段（PIP_START_SECONDS → 结束）+ 圆形蒙版 + 关键帧动画
                pip_dur = total_duration - self.PIP_START_SECONDS
                pip_tr = Timerange(start=int(self.PIP_START_SECONDS * SEC),
                                   duration=int(pip_dur * SEC))
                pip_src = Timerange(start=int(self.PIP_START_SECONDS * SEC),
                                    duration=int(pip_dur * SEC))

                # 最终 PIP 状态的 ClipSettings
                pip_clip = ClipSettings(
                    scale_x=self.PIP_SCALE,
                    scale_y=self.PIP_SCALE,
                    transform_x=self.PIP_X,
                    transform_y=self.PIP_Y,
                )

                try:
                    pip_seg = VideoSegment(oral_path, target_timerange=pip_tr,
                                           source_timerange=pip_src,
                                           clip_settings=pip_clip)
                    pip_seg.add_mask(MaskType.圆形, size=self.PIP_MASK_SIZE,
                                     feather=self.PIP_MASK_FEATHER)

                    # 关键帧：从全屏缩放到 PIP
                    trans_us = int(self.PIP_TRANSITION_SECONDS * SEC)
                    # 起始关键帧（0 = PIP 段开始时）：全屏状态
                    pip_seg.add_keyframe(KeyframeProperty.scale_x, 0, 1.0)
                    pip_seg.add_keyframe(KeyframeProperty.scale_y, 0, 1.0)
                    pip_seg.add_keyframe(KeyframeProperty.position_x, 0, 0.0)
                    pip_seg.add_keyframe(KeyframeProperty.position_y, 0, 0.0)
                    # 结束关键帧（过渡完成后）：PIP 状态
                    pip_seg.add_keyframe(KeyframeProperty.scale_x, trans_us, self.PIP_SCALE)
                    pip_seg.add_keyframe(KeyframeProperty.scale_y, trans_us, self.PIP_SCALE)
                    pip_seg.add_keyframe(KeyframeProperty.position_x, trans_us, self.PIP_X)
                    pip_seg.add_keyframe(KeyframeProperty.position_y, trans_us, self.PIP_Y)

                    script.add_segment(pip_seg, "main_video")
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] 口播 PIP 段加载失败: {e}")
            else:
                # 视频太短，不需要 PIP，全程全屏
                fs_tr = Timerange(start=0, duration=int(total_duration * SEC))
                fs_src = Timerange(start=0, duration=int(total_duration * SEC))
                try:
                    fs_seg = VideoSegment(oral_path, target_timerange=fs_tr, source_timerange=fs_src)
                    script.add_segment(fs_seg, "main_video")
                except (ValueError, FileNotFoundError) as e:
                    print(f"[DraftGenerator] 口播素材加载失败: {e}")

        # 7. 字幕
        plan_transitions = {tr["after_segment"]: tr for tr in plan.get("transitions", [])}
        a_roll_segs = []
        for seg in timeline:
            if seg.get("type") not in ("a_roll", "roll"):
                continue

            start_s = seg["start"]
            end_s = seg["end"]
            duration_s = end_s - start_s
            if duration_s <= 0:
                continue

            tr = Timerange(start=int(start_s * SEC), duration=int(duration_s * SEC))

            dialogue = seg.get("dialogue", "")
            if dialogue:
                if len(dialogue) > self.MAX_SUBTITLE_CHARS and "\n" not in dialogue:
                    mid = len(dialogue) // 2
                    dialogue = dialogue[:mid] + "\n" + dialogue[mid:]

                style_name = seg.get("subtitle_style", "body")
                text_seg = self._make_text_segment(dialogue, tr, style_name)
                if text_seg:
                    self._apply_fx(text_seg, seg.get("fx", []))
                    script.add_segment(text_seg, "subtitle")

            # inline broll
            broll_hint = seg.get("broll_hint")
            if broll_hint:
                broll_files = material_mgr.find_broll(broll_hint)
                if broll_files:
                    b_dur_s = min(duration_s, self.BROLL_MAX_DURATION)
                    b_tr = Timerange(start=int(start_s * SEC), duration=int(b_dur_s * SEC))
                    try:
                        broll_seg = VideoSegment(broll_files[0], target_timerange=b_tr)
                        broll_seg.add_background_filling("blur", blur=self.BROLL_BLUR)
                        script.add_segment(broll_seg, "broll_video")
                    except (ValueError, FileNotFoundError) as e:
                        print(f"[DraftGenerator] B-roll 加载失败，跳过: {broll_hint} ({e})")

            # sfx
            for sfx_inst in seg.get("sfx", []):
                sfx_type = sfx_inst.get("type", "")
                sfx_timing = sfx_inst.get("timing", start_s)
                if not sfx_type:
                    continue
                sfx_files = material_mgr.find_sfx(sfx_type)
                if sfx_files:
                    sfx_dur = 1
                    sfx_tr = Timerange(start=int(sfx_timing * SEC), duration=int(sfx_dur * SEC))
                    try:
                        sfx_seg = AudioSegment(sfx_files[0], target_timerange=sfx_tr, volume=0.8)
                        script.add_segment(sfx_seg, "sfx")
                    except (ValueError, FileNotFoundError) as e:
                        print(f"[DraftGenerator] 音效加载失败，跳过: {sfx_type} ({e})")

        # 8. BGM
        audio_plan = plan.get("audio", {})
        bgm_style = audio_plan.get("bgm_style", "轻节奏")
        bgm_volume = audio_plan.get("bgm_volume", 0.25)
        bgm_file = self._find_bgm_file_by_style(bgm_style, material_mgr)
        if bgm_file:
            try:
                bgm_tr = Timerange(start=0, duration=int((total_duration + self.BGM_TAIL_SECONDS) * SEC))
                bgm_seg = AudioSegment(bgm_file, target_timerange=bgm_tr, volume=bgm_volume)
                script.add_segment(bgm_seg, "bgm")
            except (ValueError, FileNotFoundError) as e:
                print(f"[DraftGenerator] BGM 加载失败，跳过: {bgm_file} ({e})")

        # 9. 保存
        script.save()
        print(f"[DraftGenerator] PIP 幻灯片草稿已生成: {draft_name}")
        return draft_name

    # ---- 内部方法 ----

    def _make_text_segment(self, text, timerange, style_name):
        """根据样式配置创建TextSegment"""
        style_cfg = self.subtitle_styles.get(style_name, self.subtitle_styles.get("body", {}))

        # TextStyle
        ts = TextStyle(
            size=style_cfg.get("size", 6.5),
            bold=style_cfg.get("bold", False),
            color=tuple(style_cfg.get("color", [1.0, 1.0, 1.0])),
            align=style_cfg.get("align", 1),
            auto_wrapping=True,
            max_line_width=0.85,
        )

        # TextBorder
        border = TextBorder(
            color=tuple(style_cfg.get("border_color", [0.0, 0.0, 0.0])),
            width=style_cfg.get("border_width", 35.0),
        )

        # TextBackground（cta样式有背景）
        bg = None
        bg_color = style_cfg.get("background_color")
        if bg_color:
            bg = TextBackground(
                color=bg_color,
                alpha=style_cfg.get("background_alpha", 0.8),
                round_radius=0.3,
                height=0.08,
                width=0.5,
            )

        return TextSegment(
            text,
            timerange,
            font=FontType.SourceHanSansCN_Regular,
            style=ts,
            border=border,
            background=bg,
        )

    # fx 类型 → TextIntro 动画映射
    FX_ANIMATION_MAP = {
        "text_pop": TextIntro.弹入,
        "keyword_highlight": TextIntro.放大,
    }

    def _apply_fx(self, text_seg, fx_list):
        """将 fx 指令应用到 TextSegment 上（原生文字动画）。"""
        for fx in fx_list:
            fx_type = fx.get("type", "")
            anim = self.FX_ANIMATION_MAP.get(fx_type)
            if anim:
                try:
                    text_seg.add_animation(anim)
                except ValueError:
                    pass  # 同类型动画只能加一次

    def _find_bgm_file(self, video_type, material_mgr):
        """根据视频类型查找BGM文件"""
        # 先从bgm_presets获取预设路径
        preset = self.bgm_presets.get(video_type)
        if preset:
            full_path = os.path.join(material_mgr.root, "bgm", preset)
            if os.path.isfile(full_path):
                return full_path

        # 回退：用material_mgr按风格关键词查找
        style_map = {
            "oral": "轻节奏",
            "vlog": "科技感",
            "interview": "温暖",
            "case": "轻节奏",
        }
        keyword = style_map.get(video_type, "轻节奏")
        bgm_files = material_mgr.find_bgm(keyword)
        return bgm_files[0] if bgm_files else None

    def _find_bgm_file_by_style(self, bgm_style, material_mgr):
        """根据风格关键词查找BGM文件（用于 generate_from_plan）"""
        # 先从bgm_presets中按风格值反查预设路径
        for preset in self.bgm_presets.values():
            if bgm_style in preset:
                full_path = os.path.join(material_mgr.root, "bgm", preset)
                if os.path.isfile(full_path):
                    return full_path

        # 回退：用material_mgr按风格关键词查找
        bgm_files = material_mgr.find_bgm(bgm_style)
        return bgm_files[0] if bgm_files else None

    @staticmethod
    def _find_segment_by_shot(timeline, shot_number):
        """根据镜号找到timeline中对应的段落"""
        for seg in timeline:
            if seg.get("index") == shot_number:
                return seg
        return None


# ---------- CLI ----------
if __name__ == "__main__":
    import sys
    from script_parser import parse_project
    from material_manager import MaterialManager
    from config_loader import load_config

    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    gen = DraftGenerator(config_path)

    proj = sys.argv[1] if len(sys.argv) > 1 else r"l:/欧兰AI新媒体/03_创作区/视频/2026-05-04_oral_冻干粉成本拆解"
    parsed = parse_project(proj)

    mgr = MaterialManager(gen.material_root)
    mgr.scan()

    name = gen.generate(parsed, mgr)
    print(f"Done: {name}")
