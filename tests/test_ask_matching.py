"""Compatibility checks for the bounded fuzzy path after ApiFit routing."""

from itertools import product

import pytest

from bottlenecks.nl import _Stems, _matches_prefix_with_typo


def _distance(a, b):
    """Reference edit distance, independent of the production one-edit shortcut."""
    previous = list(range(len(b) + 1))
    for i, char in enumerate(a, 1):
        row = [i]
        for j, other in enumerate(b, 1):
            row.append(min(previous[j] + 1, row[-1] + 1, previous[j - 1] + (char != other)))
        previous = row
    return previous[-1]


def test_prefix_matches_reference_distance():
    words = ["".join(chars) for n in range(7) for chars in product("ab", repeat=n)]
    for stem in words:
        for word in words:
            expected = _distance(word[:len(stem)], stem) <= 1
            assert _matches_prefix_with_typo(word, stem) == expected, (word, stem)


@pytest.mark.parametrize(
    "word, expected",
    [("historia", True), ("historie", True), ("hstoria", False), ("hstory", True),
     ("hixtry", False), ("histoy", True), ("hisxory", True), ("historyczny", True),
     ("hist", False), ("histroy", False), ("hixtxry", False)],
)
def test_fuzzy_stems_keep_word_boundaries(word, expected):
    matcher = _Stems(["history", "histori"], fuzzy=True)
    assert bool(matcher.matches([word], word)) is expected


def test_exact_short_and_phrase_stems_do_not_gain_fuzzy_matches():
    matcher = _Stems(["skan", "status$", "show plan", "źródło"], fuzzy=True)
    words = ["skxnuj", "statuq", "zrodlo", "zrodlo", "status"]
    assert matcher.matches(words, "show plan") == ["show plan", "zrodlo", "zrodlo", "status"]
    assert _Stems(["history"]).matches(["hstory"], "hstory") == []
