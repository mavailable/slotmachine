"""Tests for payout evaluation logic."""

from app.game.payouts import evaluate
from app.config.config import load_config


def _eval(reels):
    cfg = load_config("config.yaml")
    win, pattern = evaluate(reels, cfg, "payouts.yaml")
    return win, pattern


def test_five_of_a_kind():
    win, pattern = _eval(["🍒"] * 5)
    assert win == 1000
    assert pattern == "five_of_a_kind"


def test_four_of_a_kind():
    win, pattern = _eval(["🍒", "🍒", "🍒", "🍒", "🔔"])
    assert win == 400
    assert pattern == "four_of_a_kind"


def test_three_of_a_kind():
    win, pattern = _eval(["⭐️", "⭐️", "⭐️", "🔔", "🍋"])
    assert win == 100
    assert pattern == "three_of_a_kind"


def test_mixed_sevens():
    win, pattern = _eval(["7️⃣", "7️⃣", "🔔", "7️⃣", "🍋"])
    assert win == 200
    assert pattern == "mixed_sevens"


def test_cherries_pair():
    win, pattern = _eval(["🍒", "🍒", "🔔", "🍋", "⭐️"])
    assert win == 30
    assert pattern == "cherries_pair"


def test_no_match():
    win, pattern = _eval(["🍒", "🔔", "7️⃣", "🍋", "⭐️"])
    assert win == 0
    assert pattern is None