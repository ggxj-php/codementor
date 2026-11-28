"""掌握度：指数加权更新，简单、可解释、可调参。"""
from . import config


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def apply_attempt(store, user_id: int, exercise: dict, verdict: str,
                  hint_level: int = 0) -> list[dict]:
    """一次提交 -> 更新题目涉及知识点的掌握度，返回每个 kp 的变化。"""
    kps = exercise.get("kp_tags") or []
    target = 1.0 if verdict == "pass" else 0.0
    target = max(0.0, target - config.MASTERY_HINT_PENALTY * max(0, hint_level))
    changes = []
    for kp in kps:
        current = store.get_mastery_map(user_id).get(kp, 0.0)
        after = _clamp(current + config.MASTERY_ALPHA * (target - current))
        store.upsert_mastery_delta(user_id, kp, target - current, after)
        changes.append({
            "kp": kp,
            "before": round(current, 3),
            "after": round(after, 3),
            "delta": round(after - current, 3),
        })
    return changes
