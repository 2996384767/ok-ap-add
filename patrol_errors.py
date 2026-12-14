"""Persist S-level patrol errors (one entry per subroute start anchor)."""

import json
from datetime import datetime
from pathlib import Path

from uuid import uuid4

from src.core.user_data import PATROL_DIR
from src.patrol import Patrol
from src.patrol.store import patrol_store

ERRORS_FILE = PATROL_DIR / "last_errors.json"


def load_errors():
    try:
        doc = json.loads(ERRORS_FILE.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("errors"), list):
            return doc
    except (OSError, ValueError):
        pass
    return {"plan_key": "", "plan_name": "", "time": "", "errors": []}


def save_errors(doc):
    doc = dict(doc)
    doc["time"] = datetime.now().astimezone().isoformat(timespec="seconds")
    ERRORS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ERRORS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(ERRORS_FILE)


def same_subroute(item, sub):
    if item.get("name") and sub.name and item["name"] != sub.name:
        return False
    return item.get("area") == sub.area_id and item.get("waypoint") == sub.waypoint_id


def add_error(doc, plan, index, sub, error):
    doc = dict(doc)
    doc["plan_key"] = plan.directory.name
    doc["plan_name"] = plan.name
    errors = [item for item in doc.get("errors", []) if not same_subroute(item, sub)]
    errors.append({
        "index": index,
        "name": sub.name,
        "area": sub.area_id,
        "waypoint": sub.waypoint_id,
        "origin": list(sub.origin),
        "error": str(error),
    })
    doc["errors"] = errors
    return doc


def remove_error(doc, sub):
    doc = dict(doc)
    doc["errors"] = [item for item in doc.get("errors", []) if not same_subroute(item, sub)]
    return doc


def build_temp_plan(plan, index):
    sub = plan.subroutes[index]
    folder = patrol_store.folder("single-" + uuid4().hex[:10])
    folder.mkdir(parents=True, exist_ok=True)
    temp = Patrol.of(folder, f"单跑 {plan.name} #{index + 1}", (sub,), plan.options)
    return patrol_store._write(temp)
