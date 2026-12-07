"""The spend cap and the sampling of scripts/extraction_report.py. SYNTHETIC."""

import random
from decimal import Decimal

from scripts.extraction_report import CAP_USD, ONE_CALL_USD, may_call, spread


def test_no_call_starts_when_it_could_pass_the_cap():
    assert CAP_USD <= Decimal("0.80")
    assert may_call(CAP_USD - ONE_CALL_USD)
    assert not may_call(CAP_USD - ONE_CALL_USD + Decimal("0.000001"))


def test_the_sample_takes_each_channel_in_turn():
    rows = [("a", n) for n in range(20)] + [("b", 100)]
    picked = spread(rows, 5, random.Random(1))
    assert len(picked) == 5 and ("b", 100) in picked
    assert len(spread(rows, 99, random.Random(1))) == 21
