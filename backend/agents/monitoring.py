"""Bounded process-local agent telemetry; malformed measurements are not recorded."""
import time
from collections import deque
from copy import deepcopy
from math import isfinite
from statistics import mean
from threading import Lock

_runs = deque(maxlen=1000)
_lock = Lock()


def record_run(duration_ms, tools_used, success):
    try:
        valid_duration = type(duration_ms) in (int, float) and isfinite(duration_ms) and duration_ms >= 0
    except OverflowError:
        valid_duration = False
    if not valid_duration:
        raise ValueError("Invalid run duration")
    if type(success) is not bool:
        raise ValueError("Invalid run outcome")
    if not isinstance(tools_used, (list, tuple)) or any(
        not isinstance(name, str) or not name.strip() for name in tools_used
    ):
        raise ValueError("Invalid tool evidence")
    timestamp = time.time()
    if not isfinite(timestamp) or not 0 <= timestamp <= 8.64e12:
        raise ValueError("Invalid run timestamp")
    entry = {
        "timestamp": timestamp,
        "duration_ms": round(float(duration_ms), 2),
        "tools_used": list(tools_used),
        "success": success,
    }
    with _lock:
        _runs.append(entry)


def get_metrics():
    with _lock:
        runs = deepcopy(list(_runs))

    total = len(runs)
    successful = sum(r["success"] for r in runs)

    return {
        "total_runs": total,
        "successful_runs": successful,
        "failed_runs": total - successful,
        "success_rate": round(successful / total * 100, 2) if total else 0,
        "average_duration_ms": round(mean(r["duration_ms"] for r in runs), 2) if total else 0,
        "recent_runs": runs[-20:],
    }
