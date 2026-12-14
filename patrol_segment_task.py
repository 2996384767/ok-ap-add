"""Segment patrol by S anchor: run each subroute independently, record failures, continue."""

from ok import TaskDisabledException

from src.core.base_game_task import BaseGameTask
from src.data.page import page_main
from src.patrol.store import patrol_store
from src.tasks.onetime.run_patrol_task import RunPatrolTask

try:
    from . import patrol_errors
except ImportError:
    import patrol_errors


class PatrolSegmentTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "分段巡游（S级）"
        self.description = "以每条子路线（S 传送锚点）为单位逐段巡游；失败记录并跳过，继续下一段"
        self.default_config.update({
            "巡游计划": "",
            "失败后继续": True,
        })
        self.config_description.update({
            "巡游计划": "要分段执行的巡游计划",
            "失败后继续": "某一段失败时记录并跳到下一段",
        })
        self.config_type.update({
            "巡游计划": {"type": "drop_down", "options_provider": self.plan_choices},
        })

    def plan_choices(self):
        choices = {}
        for key in patrol_store.folders():
            try:
                plan = patrol_store.load(key)
                if plan.runnable:
                    choices[key] = plan.name
            except (OSError, ValueError, KeyError, SyntaxError):
                continue
        return choices

    def _recover(self):
        for _ in range(3):
            try:
                self.send_key("esc", after_sleep=0.4)
            except Exception:
                break
        try:
            self.ui_ensure(page_main, time_out=12)
        except Exception as exc:
            self.log_warning(f"恢复主界面失败：{exc}")
        self.sleep(2)

    def run(self):
        key = str(self.config.get("巡游计划") or "")
        if not key:
            self.log_error("未选择巡游计划")
            return
        plan = patrol_store.load(key)
        task = self.get_task_by_class(RunPatrolTask)
        if task is None:
            self.log_error("找不到运行巡游任务")
            return
        doc = {"plan_key": key, "plan_name": plan.name, "errors": []}
        old_queue = task.config.get(task.route_config_key)
        try:
            for index, sub in enumerate(plan.subroutes):
                self.executor.check_enabled()
                label = f"{index + 1}/{len(plan.subroutes)} · {sub.name or sub.area.name}"
                self.info_set("分段", label)
                self.log_info(f"分段开始：{label}")
                temp = patrol_errors.build_temp_plan(plan, index)
                task.config[task.route_config_key] = [temp.directory.name]
                try:
                    task.run()
                    self.log_info(f"分段完成：{label}")
                except TaskDisabledException:
                    raise
                except Exception as exc:
                    self.log_error(f"分段失败：{label}：{exc}")
                    doc = patrol_errors.add_error(doc, plan, index, sub, exc)
                    patrol_errors.save_errors(doc)
                    if not self.config.get("失败后继续", True):
                        raise
                    self._recover()
        finally:
            if old_queue is not None:
                task.config[task.route_config_key] = old_queue
            patrol_errors.save_errors(doc)
        count = len(doc["errors"])
        self.log_info(f"分段巡游结束：失败 {count} 段，记录在 {patrol_errors.ERRORS_FILE}")

