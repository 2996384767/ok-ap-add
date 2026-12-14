"""Retry all S-level patrol errors recorded by 分段巡游（S级）."""

from ok import TaskDisabledException

from src.core.base_game_task import BaseGameTask
from src.data.page import page_main
from src.patrol.store import patrol_store
from src.tasks.onetime.run_patrol_task import RunPatrolTask

try:
    from . import patrol_errors
except ImportError:
    import patrol_errors


class PatrolRetryErrorsTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "S级错误重跑"
        self.description = "读取最近一次分段巡游的错误子路线，逐条从 S 传送锚点重跑；成功则从清单移除"
        self.default_config.update({
            "每条重试次数": 2,
            "失败等待(秒)": 5,
        })
        self.config_description.update({
            "每条重试次数": "每条错误子路线最多跑几次",
            "失败等待(秒)": "每次失败后等待多久",
        })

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
        doc = patrol_errors.load_errors()
        if not doc.get("errors"):
            self.log_info("最近一次分段巡游没有错误子路线")
            return
        try:
            plan = patrol_store.load(doc["plan_key"])
        except (OSError, ValueError, KeyError) as exc:
            self.log_error(f"无法加载原计划：{exc}")
            return
        task = self.get_task_by_class(RunPatrolTask)
        if task is None:
            self.log_error("找不到运行巡游任务")
            return
        try:
            attempts = max(1, int(self.config.get("每条重试次数", 2)))
        except (TypeError, ValueError):
            attempts = 2
        try:
            wait = max(0.0, float(self.config.get("失败等待(秒)", 5)))
        except (TypeError, ValueError):
            wait = 5.0
        old_queue = task.config.get(task.route_config_key)
        total = len(doc["errors"])
        try:
            for position, item in enumerate(list(doc["errors"]), 1):
                self.executor.check_enabled()
                index = next(
                    (i for i, sub in enumerate(plan.subroutes) if patrol_errors.same_subroute(item, sub)),
                    None,
                )
                if index is None:
                    self.log_warning(f"跳过失效记录：{item.get('name')}（计划已改动）")
                    doc = patrol_errors.remove_error(doc, type("S", (), {"name": item.get("name"), "area_id": item.get("area"), "waypoint_id": item.get("waypoint")})())
                    patrol_errors.save_errors(doc)
                    continue
                sub = plan.subroutes[index]
                label = f"{position}/{total} · {sub.name or sub.area.name}"
                self.info_set("重跑", label)
                done = False
                for attempt in range(1, attempts + 1):
                    self.log_info(f"重跑 {label} 第 {attempt}/{attempts} 次")
                    temp = patrol_errors.build_temp_plan(plan, index)
                    task.config[task.route_config_key] = [temp.directory.name]
                    try:
                        task.run()
                        done = True
                        break
                    except TaskDisabledException:
                        raise
                    except Exception as exc:
                        self.log_error(f"失败：{label}：{exc}")
                        if attempt < attempts:
                            self.sleep(wait)
                if done:
                    self.log_info(f"成功：{label}")
                    doc = patrol_errors.remove_error(doc, sub)
                    patrol_errors.save_errors(doc)
                    continue
                doc = patrol_errors.add_error(doc, plan, index, sub, "retry failed")
                patrol_errors.save_errors(doc)
                self._recover()
        finally:
            if old_queue is not None:
                task.config[task.route_config_key] = old_queue
        remaining = len(patrol_errors.load_errors().get("errors", []))
        self.log_info(f"S级错误重跑结束：剩余 {remaining} 条，文件 {patrol_errors.ERRORS_FILE}")

