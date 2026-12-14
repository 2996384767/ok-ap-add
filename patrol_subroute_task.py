"""Re-run one failed patrol subroute with retries.

Builds a temporary single-subroute patrol plan from the selected plan and runs
that plan through the normal RunPatrolTask, so reports/telemetry stay the same
as a regular patrol. Other subroutes of the original plan are not touched.
"""

from uuid import uuid4

from ok import TaskDisabledException

from src.core.base_game_task import BaseGameTask
from src.patrol import Patrol
from src.patrol.store import patrol_store
from src.tasks.onetime.run_patrol_task import RunPatrolTask


class PatrolSubrouteRetryTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "巡游子路线重跑"
        self.description = "从巡游计划里挑一条子路线单独重跑，失败后按次数重试"
        self.default_config.update({
            "子路线": "",
            "重试次数": 2,
            "失败等待(秒)": 5,
        })
        self.config_description.update({
            "子路线": "按「计划 / 序号. 子路线名」列出，选中后只跑这一条",
            "重试次数": "失败后最多再跑几次",
            "失败等待(秒)": "每次失败后等待多久再重试",
        })
        self.config_type.update({
            "子路线": {"type": "drop_down", "options_provider": self.subroute_choices},
        })

    def subroute_choices(self):
        choices = {}
        for key in patrol_store.folders():
            try:
                plan = patrol_store.load(key)
            except (OSError, ValueError, KeyError, SyntaxError):
                continue
            if not plan.runnable:
                continue
            for index, sub in enumerate(plan.subroutes):
                label = sub.name or sub.area.name
                choices[f"{key}|{index}"] = f"{plan.name} / {index + 1}. {label}"
        return choices

    def _build_temp_plan(self, plan, index):
        sub = plan.subroutes[index]
        folder = patrol_store.folder("single-" + uuid4().hex[:10])
        folder.mkdir(parents=True, exist_ok=True)
        temp = Patrol.of(folder, f"单跑 {plan.name} #{index + 1}", (sub,), plan.options)
        return patrol_store._write(temp)

    def run(self):
        selected = str(self.config.get("子路线") or "")
        if "|" not in selected:
            self.log_error("未选择子路线")
            return
        key, index_text = selected.rsplit("|", 1)
        try:
            index = int(index_text)
            plan = patrol_store.load(key)
            if not 0 <= index < len(plan.subroutes):
                raise IndexError(index)
        except (OSError, ValueError, IndexError) as exc:
            self.log_error(f"无法加载计划或子路线：{exc}")
            return

        try:
            attempts = max(1, int(self.config.get("重试次数", 2)))
        except (TypeError, ValueError):
            attempts = 2
        try:
            wait = max(0.0, float(self.config.get("失败等待(秒)", 5)))
        except (TypeError, ValueError):
            wait = 5.0

        temp = self._build_temp_plan(plan, index)
        temp_key = temp.directory.name
        self.log_info(f"临时单跑计划：{temp.name}（{temp_key}）")
        task = self.get_task_by_class(RunPatrolTask)
        if task is None:
            self.log_error("找不到运行巡游任务")
            return
        old_queue = task.config.get(task.route_config_key)
        try:
            for attempt in range(1, attempts + 1):
                self.executor.check_enabled()
                self.info_set("重跑", f"{attempt}/{attempts}")
                self.log_info(f"子路线重跑 第 {attempt}/{attempts} 次：{plan.name} #{index + 1}")
                task.config[task.route_config_key] = [temp_key]
                try:
                    task.run()
                    self.log_info("子路线重跑完成")
                    return
                except TaskDisabledException:
                    raise
                except Exception as exc:
                    self.log_error(f"第 {attempt} 次失败：{exc}")
                    if attempt < attempts:
                        self.sleep(wait)
            self.log_error(f"子路线重跑 {attempts} 次后仍失败")
        finally:
            if old_queue is not None:
                task.config[task.route_config_key] = old_queue
