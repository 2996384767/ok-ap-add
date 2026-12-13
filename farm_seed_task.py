"""Refill the farming-hut seed warehouse (补充耕作小屋种子).

Navigation uses ok-ap's own home page detection, then clicks buttons by OCR
text (with permille coordinates as a fallback). Coordinates are integers in
permille so the ok-ap number box steps by exactly 0.001.

Every page change is verified by OCR confidence before any further click.
"""

from src.core.base_game_task import BaseGameTask
from src.data.page import page_home, page_main

FARM_KEYWORDS = ("耕作小屋", "种子管理", "收获")
SEED_KEYWORDS = ("种子仓库", "一键添加")


class FarmSeedTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "补充耕作小屋种子"
        self.description = "进家园 → 耕作小屋 → 种子管理 → 一键添加，补充种子仓库"
        self.default_config.update({
            "耕作小屋X‰": 637,
            "耕作小屋Y‰": 810,
            "种子管理X‰": 814,
            "种子管理Y‰": 897,
            "一键添加X‰": 894,
            "一键添加Y‰": 920,
            "每步等待(秒)": 1.5,
            "补充次数": 2,
            "最低置信度": 0.6,
            "种子仓库最低置信度": 0.33,
        })
        coord_description = "千分比，1 步 = 0.001（例如 637 = 0.637）"
        self.config_description.update({
            "耕作小屋X‰": "「耕作小屋」兜底横向坐标；" + coord_description,
            "耕作小屋Y‰": "「耕作小屋」兜底纵向坐标；" + coord_description,
            "种子管理X‰": "「种子管理」兜底横向坐标；" + coord_description,
            "种子管理Y‰": "「种子管理」兜底纵向坐标；" + coord_description,
            "一键添加X‰": "「一键添加」兜底横向坐标；" + coord_description,
            "一键添加Y‰": "「一键添加」兜底纵向坐标；" + coord_description,
            "每步等待(秒)": "每次点击/切页后的等待时间",
            "补充次数": "点几次「一键添加」",
            "最低置信度": "页面 OCR 关键词命中率达到该值才继续，默认 0.6",
            "种子仓库最低置信度": "种子仓库进入门槛，默认 0.33（命中一个关键词即可）",
        })
        self.config_type.update({
            "耕作小屋X‰": {"min": 0, "max": 1000, "step": 1},
            "耕作小屋Y‰": {"min": 0, "max": 1000, "step": 1},
            "种子管理X‰": {"min": 0, "max": 1000, "step": 1},
            "种子管理Y‰": {"min": 0, "max": 1000, "step": 1},
            "一键添加X‰": {"min": 0, "max": 1000, "step": 1},
            "一键添加Y‰": {"min": 0, "max": 1000, "step": 1},
        })

    def _num(self, key, default):
        try:
            return float(self.config.get(key, default))
        except (TypeError, ValueError):
            return default

    def _permille(self, key, default):
        try:
            return float(self.config.get(key, default)) / 1000.0
        except (TypeError, ValueError):
            return default / 1000.0

    def _wait(self):
        self.sleep(self._num("每步等待(秒)", 1.5))

    def _ocr_data(self):
        """OCR the game content only; drop window borders (white margins)."""
        frame = self.next_frame()
        if frame is None:
            return [], [], 0, 0
        height, width = frame.shape[:2]
        mx = max(1, int(width * 0.01))
        my = max(1, int(height * 0.01))
        crop = frame[my:height - my, mx:width - mx]
        boxes = self.ocr(frame=crop)
        names = [str(getattr(box, "name", "") or "") for box in boxes]
        return boxes, names, mx, my

    def _confidence(self, keywords):
        _, names, _, _ = self._ocr_data()
        if not names:
            return 0.0
        hits = sum(1 for keyword in keywords if any(keyword in name for name in names))
        return hits / len(keywords)

    def _click_text(self, word, fallback_x, fallback_y):
        boxes, names, offset_x, offset_y = self._ocr_data()
        for box, name in zip(boxes, names):
            if word in name:
                x, y = box.center()
                self.click(int(x + offset_x), int(y + offset_y), after_sleep=0.6)
                self.log_info(f"OCR 点击：{word}")
                return True
        self.click(int(round(fallback_x * 1920)), int(round(fallback_y * 1080)), after_sleep=0.6)
        self.log_warning(f"OCR 未找到「{word}」，改用兜底坐标 {fallback_x:.3f},{fallback_y:.3f}")
        return False

    def _check_page(self, keywords, label, threshold_key="最低置信度"):
        self._wait()
        confidence = self._confidence(keywords)
        self.log_info(f"{label} 页面置信度 {confidence:.0%}")
        threshold = self._num(threshold_key, 0.6 if threshold_key == "最低置信度" else 0.33)
        if confidence < threshold:
            self.log_error(f"{label} 页面置信度不足，停止以避免误操作")
            return False
        return True

    def _dismiss_leave_home(self):
        try:
            frame = self.next_frame()
            if frame is None:
                return False
            boxes = self.ocr(frame=frame)
            names = [str(getattr(box, "name", "") or "") for box in boxes]
            if not any("离开家园" in name for name in names):
                return False
            for box, name in zip(boxes, names):
                if "取消" in name:
                    self.click_box(box, after_sleep=0.5)
                    self.log_info("已关闭“是否要离开家园”提示")
                    return True
            self.send_key("esc", after_sleep=0.5)
            return True
        except Exception as exc:
            self.log_warning(f"处理离开家园弹窗失败：{exc}")
            return False

    def _clear_leave_home(self, attempts=4):
        for _ in range(attempts):
            if not self._dismiss_leave_home():
                return False
            self.sleep(0.3)
        return True

    def run(self):
        if not self.ui_ensure(page_main):
            self.log_error("未能回到主界面，停止")
            return
        # Enter the home hub through the ESC menu path (page_home's own
        # navigation), not by pressing H.
        if not self.ui_ensure(page_home, time_out=30):
            self._clear_leave_home()
            self.ui_ensure(page_home, time_out=15)
        if not self.ui_ensure(page_home, time_out=5):
            self.log_error("未能进入家园中枢，停止")
            return

        self._click_text("耕作小屋", self._permille("耕作小屋X‰", 637), self._permille("耕作小屋Y‰", 810))
        if not self._check_page(FARM_KEYWORDS, "耕作小屋"):
            return

        self._click_text("种子管理", self._permille("种子管理X‰", 814), self._permille("种子管理Y‰", 897))
        if not self._check_page(SEED_KEYWORDS, "种子仓库", "种子仓库最低置信度"):
            return

        rounds = max(1, int(self._num("补充次数", 2)))
        for index in range(rounds):
            self._click_text("一键添加", self._permille("一键添加X‰", 894), self._permille("一键添加Y‰", 920))
            self._wait()
            self.log_info(f"一键添加 {index + 1}/{rounds}")

        self.send_key("esc", after_sleep=0.6)
        self.send_key("esc", after_sleep=0.6)
        self.log_info("补充耕作小屋种子完成")


