"""Regression tests for 0.8.3.

Three defects in ``bytes_human`` and one in ``SamplingHandler``. All four are
"the code ran and returned something plausible", which is why the existing
suite never saw them.

1. ``bytes_human(1023.9999)`` returned ``"1024.0 B"`` -- 1024 bytes labelled
   with the *byte* unit. The unit was chosen before the value was rounded, so
   any value within one ULP of a boundary printed a number equal to the next
   unit's base while carrying this unit's label. Callers that strip the suffix
   and parse the number get a 1024x error.

2. ``bytes_human(1023.99, precision=0)`` returned ``"1023 B"`` -- it truncated
   where ``f"{value:.0f}"`` would have rounded to 1024. An explicit precision
   of zero is still a rounding request.

3. ``bytes_human(float("inf"))`` raised ``OverflowError`` from ``int(value)``.
   The function advertises a NaN guard; infinity is the other non-finite float
   and it turned a log line into a crash inside the logging call.

4. ``SamplingHandler(rates={logging.DEBUG: 0.0})`` stored the key ``"10"`` and
   looked up ``"DEBUG"``, so the rate read back as 1.0 and every DEBUG record
   was kept. An integer level -- the form the stdlib itself uses -- was
   silently discarded.
"""

import logging

import pytest

from tiny_log import SamplingHandler, bytes_human


class TestBytesHumanUnitBoundary:
    """Defect 1: a value that rounds up must also move units."""

    def test_just_below_kb_does_not_report_1024_b(self):
        # 1023.9999 is less than 1024 bytes, so it *is* in the byte unit --
        # but it cannot be rendered as "1024.0 B". Either keep it under 1024
        # ("1023.9 B") or promote it ("1 KB"); it must not say "1024.0 B".
        got = bytes_human(1023.9999)
        assert got != "1024.0 B"
        assert got == "1 KB", got

    def test_just_below_mb_does_not_report_1024_kb(self):
        got = bytes_human(1048575.99)
        assert got != "1024.0 KB"
        assert got == "1 MB", got

    def test_boundary_is_exact_at_the_base(self):
        assert bytes_human(1024) == "1 KB"
        assert bytes_human(1024 * 1024) == "1 MB"
        assert bytes_human(1024 ** 3) == "1 GB"

    def test_rounding_never_emits_a_full_base_in_a_lower_unit(self):
        # No output may contain "1024" with a unit other than PB (the top
        # unit, which has nowhere to promote to).
        for value in (1023.5, 1023.9, 1023.9999, 1048575.5, 1048575.999,
                      1073741823.5):
            out = bytes_human(value)
            number = float(out.split()[0])
            unit = out.split()[1]
            if unit != "PB":
                assert number < 1024, (value, out)


class TestBytesHumanPrecisionZero:
    """Defect 2: precision=0 truncated instead of rounding."""

    def test_precision_zero_rounds_half_up(self):
        # 1023.6 rounds to 1024 bytes, which is 1 KB once promoted -- the
        # point is that it does NOT truncate back to "1023 B".
        assert bytes_human(1023.6, precision=0) == "1 KB"
        assert bytes_human(1023.4, precision=0) == "1023 B"

    def test_precision_zero_keeps_existing_contract(self):
        # 1500 bytes = 1.46484375 KB -> "1 KB" at precision 0 (unchanged).
        assert bytes_human(1500, precision=0) == "1 KB"
        assert bytes_human(0, precision=0) == "0 B"


class TestBytesHumanNonFinite:
    """Defect 3: infinity raised inside a logging call."""

    def test_infinity_does_not_raise(self):
        got = bytes_human(float("inf"))
        assert isinstance(got, str)
        assert "inf" in got.lower()

    def test_nan_still_does_not_raise(self):
        assert bytes_human(float("nan")) == "NaN B"

    def test_negative_infinity_does_not_raise(self):
        got = bytes_human(float("-inf"))
        assert isinstance(got, str)
        assert "inf" in got.lower()


class TestSamplingHandlerIntegerLevelKeys:
    """Defect 4: an int level key was stored as a string and never matched."""

    def test_integer_level_key_is_honoured(self):
        handler = SamplingHandler(rates={logging.DEBUG: 0.0}, seed=1)
        assert handler.should_sample(logging.DEBUG) is False

    def test_integer_level_key_is_normalised_to_its_name(self):
        handler = SamplingHandler(rates={logging.DEBUG: 0.0}, seed=1)
        assert handler.rates.get("DEBUG") == 0.0
        assert "10" not in handler.rates

    def test_string_name_still_works(self):
        handler = SamplingHandler(rates={"debug": 0.0}, seed=1)
        assert handler.should_sample(logging.DEBUG) is False

    def test_unmapped_levels_default_to_keep(self):
        handler = SamplingHandler(rates={logging.DEBUG: 0.0}, seed=1)
        assert handler.should_sample(logging.ERROR) is True
