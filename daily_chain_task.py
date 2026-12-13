"""In-process daily chain task for ok-ap.

Runs the existing one-time tasks sequentially inside the same ok-ap process:
daily -> patrol -> route -> mill -> home order. No child process, no cleanup
step, so it is safe to start from ok-ap's own scheduler.
"""

from ok import TaskDisabledException

from src.core.base_game_task import BaseGameTask
from src.tasks.onetime.daily_task import DailyTask
from src.tasks.onetime.home_mill_task import HomeMillTask
from src.tasks.onetime.home_order_task import HomeOrderTask
from src.tasks.onetime.run_patrol_task import RunPatrolTask
from cloud.window_route import RunRouteTask

STEPS = (
    ("一键日常", DailyTask),
    ("运行巡游", RunPatrolTask),
    ("运行路线", RunRouteTask),
    ("磨坊生产", HomeMillTask),
    ("一键家园订单", HomeOrderTask),
)


class DailyChainTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "每日串行"
        self.description = "按顺序执行：日常 → 巡游 → 路线 → 磨坊 → 订单（同一进程内串行）"
        self.support_schedule_task = True
        self.default_config.update({name: True for name, _ in STEPS})
        self.default_config.setdefault("步骤间等待(秒)", 2)
        self.config_description.update({name: "执行该步骤" for name, _ in STEPS})
        self.config_description.setdefault("步骤间等待(秒)", "每步结束后等待的秒数")

    def run(self):
        total = len(STEPS)
        for position, (name, cls) in enumerate(STEPS, 1):
            self.executor.check_enabled()
            if not self.config.get(name, True):
                self.log_info(f"跳过：{name}")
                continue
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
