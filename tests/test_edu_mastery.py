"""掌握度测试。"""
import pytest

from deck.edu import config, content, mastery
from deck.edu.store import EduStore


@pytest.fixture()
def store(tmp_path):
    s = EduStore(str(tmp_path / "edu.db")).init()
    s.upsert_content(content.COURSE, content.CHAPTER, content.EXERCISES)
    return s


def test_pass_increases_mastery(store):
    exercise = next(e for e in content.EXERCISES if e["id"] == 13)
    changes = mastery.apply_attempt(store, 1, exercise, "pass", hint_level=0)
    assert changes
    for change in changes:
        assert change["after"] == pytest.approx(config.MASTERY_ALPHA, abs=1e-6)
    assert store.get_mastery_map(1)


def test_hint_penalty_reduces_gain(store):
    exercise = next(e for e in content.EXERCISES if e["id"] == 14)
    changes = mastery.apply_attempt(store, 2, exercise, "pass", hint_level=2)
    assert changes[0]["after"] < config.MASTERY_ALPHA


def test_fail_lowers_mastery(store):
    exercise = next(e for e in content.EXERCISES if e["id"] == 15)
    mastery.apply_attempt(store, 3, exercise, "pass", hint_level=0)
    before = store.get_mastery_map(3)[exercise["kp_tags"][0]]
    mastery.apply_attempt(store, 3, exercise, "fail", hint_level=0)
    after = store.get_mastery_map(3)[exercise["kp_tags"][0]]
    assert after < before


def test_score_is_clamped(store):
    exercise = next(e for e in content.EXERCISES if e["id"] == 16)
    for _ in range(10):
        mastery.apply_attempt(store, 4, exercise, "pass", hint_level=0)
    assert 0 <= store.get_mastery_map(4)[exercise["kp_tags"][0]] <= 1
