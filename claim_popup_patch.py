"""Dismiss the weekly-exp-cap popup inside the existing claim loops.

Monkey-patches BaseGameTask.handle_claim_popup on the ClaimDailyTask class:
the claim loops already call that method after each click, so the extra OCR
check only runs while a claim task is active, never in other tasks.
"""

import time

from src.tasks.onetime.claim_daily_task import ClaimDailyTask

_ORIGINAL = ClaimDailyTask.handle_claim_popup
CONFIRM_LABELS = ("确认", "確定", "确定", "OK")
_CHECK_INTERVAL = 0.6


def _patched(self):
    try:
        if _ORIGINAL(self):
            return True
    except Exception:
        pass
    now = time.monotonic()
    last = getattr(self, "_okap_popup_check_at", 0.0)
    if now - last < _CHECK_INTERVAL:
        return False
    self._okap_popup_check_at = now
    try:
        frame = self.next_frame()
        if frame is None:
            return False
        boxes = self.ocr(frame=frame)
        names = [str(getattr(box, "name", "") or "") for box in boxes]
        if not any("经验值上限" in name for name in names):
            return False
        for box, name in zip(boxes, names):
            if name.strip() in CONFIRM_LABELS:
                self.click_box(box, after_sleep=0.5)
                self.log_info("已关闭“本周游记经验值上限”提示")
                return True
        self.send_key("enter", after_sleep=0.5)
        self.log_info("已关闭“本周游记经验值上限”提示（回车）")
        return True
    except Exception as exc:
        try:
            self.log_warning(f"经验上限弹窗处理失败：{exc}")
        except Exception:
            pass
        return False


_ORIGINAL_LOOP = ClaimDailyTask.loop


def _patched_loop(self, time_out=10.0, *args, **kwargs):
    """Give long waits in the claim task more room for popups to clear."""
    try:
        value = float(time_out)
        if value >= 30:
            time_out = min(300.0, value * 2)
    except (TypeError, ValueError):
        pass
    return _ORIGINAL_LOOP(self, time_out, *args, **kwargs)


if not getattr(ClaimDailyTask, "_okap_popup_patched", False):
    ClaimDailyTask.handle_claim_popup = _patched
    ClaimDailyTask.loop = _patched_loop
    ClaimDailyTask._okap_popup_patched = True
