"""In-process daily chain task for ok-ap.

Runs the existing one-time tasks sequentially inside the same ok-ap process:
daily -> patrol -> route -> mill -> home order. No child process, no cleanup
step, so it is safe to start from ok-ap's own scheduler.

Also dismisses the weekly-exp-cap popup that otherwise blocks map and claim
detection ("已达本周游记经验值上限").
"""

from ok import TaskDisabledException

try:
    from . import claim_popup_patch  # noqa: F401
    from .farm_seed_task import FarmSeedTask
except ImportError:
    import claim_popup_patch  # noqa: F401
    from farm_seed_task import FarmSeedTask

from src.core.base_game_task import BaseGameTask
from src.tasks.onetime.daily_task import DailyTask
from src.tasks.onetime.home_mill_task import HomeMillTask
from src.tasks.onetime.home_order_task import HomeOrderTask
from src.tasks.onetime.run_patrol_task import RunPatrolTask
from cloud.window_route import RunRouteTask

STEPS = (
    ("一键日常", DailyTask),
    ("补充耕作小屋种子", FarmSeedTask),
    ("磨坊生产", HomeMillTask),
    ("一键家园订单", HomeOrderTask),
    ("运行巡游", RunPatrolTask),
    ("运行路线", RunRouteTask),
)

CONFIRM_LABELS = ("确认", "確定", "确定", "OK")


class DailyChainTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "每日串行"
        self.description = "按顺序执行：日常 → 巡游 → 路线 → 磨坊 → 订单（同一进程内串行）"
        self.support_schedule_task = True
        self.default_config.update({name: True for name, _ in STEPS})
        self.default_config.setdefault("步骤间等待(秒)", 2)
        self.default_config.setdefault("关闭经验上限弹窗", True)
        self.config_description.update({name: "执行该步骤" for name, _ in STEPS})
        self.config_description.setdefault("步骤间等待(秒)", "每步结束后等待的秒数")
        self.config_description.setdefault("关闭经验上限弹窗", "每步开始前识别并关闭“本周游记经验值上限”提示")

    def _dismiss_exp_cap_popup(self):
        """Detect and close the weekly-exp-cap popup; returns True when closed."""
        if not self.config.get("关闭经验上限弹窗", True):
            return False
        try:
            frame = self.next_frame()
            if frame is None:
                return False
            boxes = self.ocr(frame=frame)
        except Exception as exc:
            self.log_warning(f"弹窗检测失败：{exc}")
            return False
        names = [str(getattr(box, "name", "") or "") for box in boxes]
        if not any("经验值上限" in name for name in names):
            return False
        confirm = None
        for box, name in zip(boxes, names):
            if name.strip() in CONFIRM_LABELS:
                confirm = box
                break
        try:
            if confirm is not None:
                self.click_box(confirm, after_sleep=0.5)
            else:
                self.send_key("enter", after_sleep=0.5)
            self.log_info("已关闭“本周游记经验值上限”提示")
            return True
        except Exception as exc:
            self.log_warning(f"关闭弹窗失败：{exc}")
            return False

    def _ensure_hud(self, attempts=4):
        """Press Esc up to 4 times until the world HUD is visible again."""
        for _ in range(attempts):
            try:
                frame = self.next_frame()
                if frame is not None and self._map_hud(frame):
                    return True
            except Exception:
                pass
            try:
                self.send_key("esc", after_sleep=0.5)
            except Exception:
                return False
        try:
            frame = self.next_frame()
            ok = bool(frame is not None and self._map_hud(frame))
        except Exception:
            ok = False
        if not ok:
            self.log_warning("已按 Esc 4 次，仍未确认回到大世界 HUD")
        return ok

    def run(self):
        self._dismiss_exp_cap_popup()
        self._ensure_hud()
        total = len(STEPS)
        for position, (name, cls) in enumerate(STEPS, 1):
            self.executor.check_enabled()
            if not self.config.get(name, True):
                self.log_info(f"跳过：{name}")
                continue
            self._dismiss_exp_cap_popup()
            self._ensure_hud()
            task = self.get_task_by_class(cls)
            if task is None:
                self.log_warning(f"找不到任务：{name}")
                continue
            self.info_set("当前步骤", f"{position}/{total} · {name}")
            self.log_info(f"开始：{name}（{type(task).__name__}）")
            try:
                task.run()
            except TaskDisabledException:
                raise
            except Exception as exc:
                self.log_error(f"失败：{name}：{exc}")
                continue
            self.log_info(f"完成：{name}")
            try:
                wait = float(self.config.get("步骤间等待(秒)", 2))
            except (TypeError, ValueError):
                wait = 2
            if wait > 0 and position < total:
                self.sleep(wait)
