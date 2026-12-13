"""Refill the farming-hut seed warehouse (补充耕作小屋种子).

Flow (based on ok-ap's own home navigation):
  main HUD --H--> 家园中枢 --耕作小屋--> 耕作小屋 --种子管理--> 种子仓库 --一键添加-->

Button positions are fractions of 1920x1080 and can be overridden in the task
config if a click lands slightly off.
"""

from src.core.base_game_task import BaseGameTask
from src.data.page import page_home, page_main


class FarmSeedTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "补充耕作小屋种子"
        self.description = "进家园 → 耕作小屋 → 种子管理 → 一键添加，补充种子仓库"
        self.default_config.update({
            "耕作小屋X": 0.637,
            "耕作小屋Y": 0.912,
            "种子管理X": 0.814,
            "种子管理Y": 0.897,
            "一键添加X": 0.894,
            "一键添加Y": 0.920,
            "每步等待(秒)": 1.5,
            "补充次数": 1,
        })
        self.config_description.update({
            "耕作小屋X": "家园中枢底部「耕作小屋」按钮的横向比例",
            "耕作小屋Y": "家园中枢底部「耕作小屋」按钮的纵向比例",
            "种子管理X": "耕作小屋内「种子管理」按钮的横向比例",
            "种子管理Y": "耕作小屋内「种子管理」按钮的纵向比例",
            "一键添加X": "种子仓库内「一键添加」按钮的横向比例",
            "一键添加Y": "种子仓库内「一键添加」按钮的纵向比例",
            "每步等待(秒)": "每次点击/切页后的等待时间",
            "补充次数": "点几次「一键添加」",
        })

    def _num(self, key, default):
        try:
            return float(self.config.get(key, default))
        except (TypeError, ValueError):
            return default

    def _wait(self):
        self.sleep(self._num("每步等待(秒)", 1.5))

    def _click_frac(self, fx, fy):
        self.click(int(round(fx * 1920)), int(round(fy * 1080)), after_sleep=0.5)

    def _wait_text(self, texts, timeout=12.0):
        for frame in self.loop(time_out=timeout, raise_if_time_out=False):
            if frame is None:
                continue
            if self.ocr(match=list(texts), frame=frame):
                return True
        return False

    def _dismiss_leave_home(self):
        """Close the '是否要离开家园？' confirmation if it is on screen."""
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
            # Fallback: Esc also cancels the dialog.
            self.send_key("esc", after_sleep=0.5)
            self.log_info("已按 Esc 关闭“是否要离开家园”提示")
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
        # Manual H entry, exactly as before. page_home itself is ok-ap's own
        # detection (FeatureList.home_kibo_manage); we add no extra check.
        if not self.ui_ensure(page_main):
            self.log_error("未能回到主界面，停止")
            return
        self.send_key("h", after_sleep=1.2)
        self._clear_leave_home()
        if not self.ui_ensure(page_home, time_out=15):
            self._clear_leave_home()
            self.ui_ensure(page_home, time_out=15)
        if not self.ui_ensure(page_home, time_out=5):
            self.log_error("未能进入家园中枢，停止")
            return

        self._click_frac(self._num("耕作小屋X", 0.637), self._num("耕作小屋Y", 0.912))
        self._wait()
        if not self._wait_text(("耕作小屋",), timeout=12):
            self.log_warning("未识别到「耕作小屋」标题，仍尝试继续")

        self._click_frac(self._num("种子管理X", 0.814), self._num("种子管理Y", 0.897))
        self._wait()
        if not self._wait_text(("种子仓库",), timeout=12):
            self.log_warning("未识别到「种子仓库」标题，仍尝试继续")

        rounds = int(self._num("补充次数", 1))
        for index in range(max(1, rounds)):
            self._click_frac(self._num("一键添加X", 0.894), self._num("一键添加Y", 0.920))
            self._wait()
            self.log_info(f"一键添加 {index + 1}/{rounds}")

        self.send_key("esc", after_sleep=0.6)
        self.send_key("esc", after_sleep=0.6)
        self.log_info("补充耕作小屋种子完成")

