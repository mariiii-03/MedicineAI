"""WHO IMCI fast-breathing cutoffs and the display/classification rounding rule."""
import pytest

from tachycam.triage import FAST, NOT_FAST, OUT_OF_SCOPE, RECOUNT, imci_cutoff, triage


@pytest.mark.parametrize("age,cutoff", [(0, 60), (1.9, 60), (2, 50), (11.9, 50), (12, 40), (59.9, 40),
                                        (60, None), (-1, None)])
def test_imci_cutoffs(age, cutoff):
    assert imci_cutoff(age) == cutoff


@pytest.mark.parametrize("rate,level", [(39.4, NOT_FAST), (39.5, FAST), (40.0, FAST), (55.0, FAST)])
def test_classification_matches_the_displayed_number(rate, level):
    assert triage(rate, True, age_months=14).level == level


def test_refused_reading_always_asks_for_recount():
    assert triage(70.0, False, age_months=14).level == RECOUNT


def test_older_than_five_is_out_of_scope():
    t = triage(30.0, True, age_months=240)
    assert t.level == OUT_OF_SCOPE and t.cutoff_bpm is None
