"""Payout table evaluation for the slot machine.

The payout scheme is defined in a YAML file (``payouts.yaml``) where
each entry specifies a pattern name, conditions and the associated
winning amount. Patterns are resolved in the order defined by
``resolution_order``; the first matching pattern determines the
payout. Supported condition keys in the YAML are:

* ``reels``: an integer specifying the number of identical symbols
  required. Must be combined with ``symbols_any: true`` to indicate
  that any symbol can form the match. For example a value of 4 means
  any four identical symbols yield a payout.
* ``contains``: a list of symbols that must all appear in the final
  reels, regardless of order or position. Duplicate entries require
  that many occurrences. This allows patterns like "three sevens".
* ``exact``: a list of symbols that must appear exactly (at least)
  that many times in the spin. For example ["🍒", "🍒"] matches two
  cherries anywhere.

If no pattern matches, a zero payout is returned.
"""

from __future__ import annotations

import yaml
from functools import lru_cache
from typing import Dict, List, Tuple, Optional


@lru_cache(maxsize=8)
def _load_payouts(path: str) -> Dict[str, any]:
    """Load the payouts YAML file and return the parsed structure.

    The result is cached to avoid reloading the YAML file on every
    evaluation call. If the file cannot be read or parsed a
    ``ValueError`` is raised.

    Args:
        path: Path to the YAML file.

    Returns:
        Parsed Python dictionary.
    """
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError("payouts YAML must define a mapping at the root")
    return data


def evaluate(reels: List[str], cfg, payouts_path: str) -> Tuple[int, Optional[str]]:
    """Evaluate the spin result against the payout table.

    Args:
        reels: List of symbols resulting from the spin.
        cfg: Configuration object (unused but reserved for future use).
        payouts_path: Path to the payouts YAML file.

    Returns:
        A tuple ``(win, pattern_name)`` where ``win`` is the amount
        awarded for the matched pattern (or zero if no pattern) and
        ``pattern_name`` is the identifier of the matched pattern. If no
        pattern matches, ``pattern_name`` is ``None``.
    """
    payouts = _load_payouts(payouts_path)
    patterns: Dict[str, dict] = payouts.get("patterns", {})
    order: List[str] = payouts.get("resolution_order", list(patterns.keys()))
    # Build frequency count of symbols
    freq: Dict[str, int] = {}
    for sym in reels:
        freq[sym] = freq.get(sym, 0) + 1
    for name in order:
        rule = patterns.get(name)
        if not rule:
            continue
        # general multi-of-a-kind patterns
        if rule.get("symbols_any") and "reels" in rule:
            n = int(rule["reels"])
            # check if any symbol appears at least n times
            if any(count >= n for count in freq.values()):
                return int(rule.get("win", 0)), name
        # contains list pattern
        if "contains" in rule:
            required = list(rule["contains"])
            temp_freq = freq.copy()
            ok = True
            for sym in required:
                if temp_freq.get(sym, 0) > 0:
                    temp_freq[sym] -= 1
                else:
                    ok = False
                    break
            if ok:
                return int(rule.get("win", 0)), name
        # exact list: ensure at least len(list) occurrences of the first symbol
        if "exact" in rule:
            exact_list = list(rule["exact"])
            # group by symbol
            count_required: Dict[str, int] = {}
            for sym in exact_list:
                count_required[sym] = count_required.get(sym, 0) + 1
            ok = True
            for sym, needed in count_required.items():
                if freq.get(sym, 0) < needed:
                    ok = False
                    break
            if ok:
                return int(rule.get("win", 0)), name
    # no match
    return 0, None