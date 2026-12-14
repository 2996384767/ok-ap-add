"""Re-run a single recorded route with outer retries.

The route task itself already retries shiny routes internally (3 start
attempts). This task adds a user-configurable outer retry loop around one
selected route, so a failed route can be retried without re-running the whole
queue.
"""

from ok import TaskDisabledException

from cloud.window_route import RunRouteTask
from src.core.base_game_task import BaseGameTask
from src.route.registry import route_labels
from src.route.store import route_store


class SingleRouteRetryTask(BaseGameTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "单条路线重跑"
        self.description = "选择一条已录制路线，失败后按次数重跑（不影响队列里的其他路线）"
        self.default_config.update({
            "路线": "",
            "重试次数": 2,
            "失败等待(秒)": 5,
        })
        self.config_description.update({
            "路线": "要重跑的路线",
            "重试次数": "失败后最多再跑几次",
            "失败等待(秒)": "每次失败后等待多久再重试",
        })
        self.config_type.update({
            "路线": {"type": "drop_down", "options_provider": self.route_choices},
        })

    def route_choices(self):
        choices = {}
        for key in route_store.folders():
            try:
                route = route_store.load(key)
                if route.runnable and route.type_id in route_labels(route):
                    choices[key] = f"{route.name} ({key})"
            except (OSError, ValueError, KeyError, SyntaxError):
                continue
        return choices

    def run(self):
        key = str(self.config.get("路线") or "")
        if not key:
            self.log_error("未选择路线")
            return
        task = self.get_task_by_class(RunRouteTask)
        if task is None:
            self.log_error("找不到运行路线任务")
            return
        try:
            attempts = max(1, int(self.config.get("重试次数", 2)))
        except (TypeError, ValueError):
            attempts = 2
        try:
            wait = max(0.0, float(self.config.get("失败等待(秒)", 5)))
        except (TypeError, ValueError):
            wait = 5.0
        for attempt in range(1, attempts + 1):
            self.executor.check_enabled()
            self.info_set("重跑", f"{attempt}/{attempts}")
            self.log_info(f"单条路线重跑 第 {attempt}/{attempts} 次：{key}")
            task.single_route_key = key
            try:
                task.run()
                self.log_info("单条路线完成")
                return
            except TaskDisabledException:
                task.single_route_key = None
                raise
            except Exception as exc:
                self.log_error(f"第 {attempt} 次失败：{exc}")
                task.single_route_key = None
                if attempt < attempts:
                    self.sleep(wait)
        self.log_error(f"单条路线重跑 {attempts} 次后仍失败")
