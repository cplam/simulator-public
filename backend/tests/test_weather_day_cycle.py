"""Tests for WeatherModel day-cycle phases and weather step interval."""
import sys, os, math
from datetime import datetime, timedelta, timezone

# Ensure the backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from src.WeatherModel import WeatherModel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_model(sunrise: float = 7.0, sunset: float = 19.0) -> WeatherModel:
    """Return a WeatherModel with configurable sunrise/sunset."""
    m = WeatherModel()
    m._static_sunrise_hour = sunrise
    m._static_sunset_hour = sunset
    return m


def _phase_at(hour: float, sunrise: float = 7.0, sunset: float = 19.0) -> str:
    m = _make_model(sunrise, sunset)
    return m._classify_day_phase(hour, sunrise, sunset, m.twilight_width)


ALL_VALID_PHASES = {
    "dawn", "early-morning", "mid-morning", "late-morning",
    "noon",
    "early-afternoon", "mid-afternoon", "late-afternoon",
    "dusk",
    "evening", "early-night", "night",
    "midnight",
    "deep-night", "pre-dawn",
}


# ---------------------------------------------------------------------------
# Day-phase classification – normal case (sunrise 07:00, sunset 19:00)
# ---------------------------------------------------------------------------

class TestDayPhaseClassification:
    """Verify every hour maps to a valid granular phase."""

    def test_dawn_at_sunrise(self):
        assert _phase_at(7.0) == "dawn"

    def test_dawn_just_before_sunrise(self):
        assert _phase_at(6.6) == "dawn"  # 06:36

    def test_dawn_just_after_sunrise(self):
        assert _phase_at(7.4) == "dawn"  # 07:24

    def test_noon_center(self):
        assert _phase_at(12.0) == "noon"

    def test_noon_window_start(self):
        # 11:30 is inside noon (±30 min → 11:30-12:30)
        assert _phase_at(11.5) == "noon"

    def test_noon_window_end(self):
        # 12:29 should still be noon (12:30 is excluded)
        assert _phase_at(12.48) == "noon"  # 12:28.8

    def test_just_before_noon_window(self):
        assert _phase_at(11.45) != "noon"  # 11:27 → late-morning

    def test_just_after_noon_window(self):
        assert _phase_at(12.55) != "noon"  # 12:33 → early-afternoon

    def test_dusk_at_sunset(self):
        assert _phase_at(19.0) == "dusk"

    def test_dusk_just_before_sunset(self):
        assert _phase_at(18.6) == "dusk"

    def test_midnight_center(self):
        assert _phase_at(0.0) == "midnight"

    def test_midnight_window_before(self):
        # 23:30 is inside midnight (±30 min → 23:30-00:30)
        assert _phase_at(23.5) == "midnight"

    def test_midnight_window_after(self):
        # 00:29 should still be midnight
        assert _phase_at(0.48) == "midnight"  # 00:28.8

    def test_just_before_midnight_window(self):
        assert _phase_at(23.45) != "midnight"  # 23:27 → night

    def test_just_after_midnight_window(self):
        assert _phase_at(0.55) != "midnight"  # 00:33 → deep-night

    def test_morning_phases_exist(self):
        # Between 07:30 (dawn_end) and 11:30 (noon_start)
        morning_phases = set()
        for m in range(450, 690, 1):
            h = m / 60.0
            morning_phases.add(_phase_at(h))
        assert "early-morning" in morning_phases
        assert "mid-morning" in morning_phases
        assert "late-morning" in morning_phases

    def test_afternoon_phases_exist(self):
        # Between 12:30 (noon_end) and 18:30 (dusk_start)
        afternoon_phases = set()
        for m in range(750, 1110, 1):
            h = m / 60.0
            afternoon_phases.add(_phase_at(h))
        assert "early-afternoon" in afternoon_phases
        assert "mid-afternoon" in afternoon_phases
        assert "late-afternoon" in afternoon_phases

    def test_evening_early_night_night_phases(self):
        # Between 19:30 (dusk_end) and 23:30 (midnight_start)
        phases = set()
        for m in range(1170, 1410, 1):
            h = m / 60.0
            phases.add(_phase_at(h))
        assert "evening" in phases
        assert "early-night" in phases
        assert "night" in phases

    def test_deep_night_and_pre_dawn(self):
        # Between 00:30 (midnight_end) and 06:30 (dawn_start)
        phases = set()
        for m in range(30, 390, 1):
            h = m / 60.0
            phases.add(_phase_at(h))
        assert "deep-night" in phases
        assert "pre-dawn" in phases

    def test_all_24h_mapped_to_valid_phase(self):
        """Every minute of the day should produce a valid phase."""
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h)
            assert phase in ALL_VALID_PHASES, f"Invalid phase '{phase}' at {h:.2f}h ({minute} min)"

    def test_no_gaps_full_sweep(self):
        """Sweep every minute; the set of observed phases should cover all expected phases."""
        observed = set()
        for minute in range(1440):
            h = minute / 60.0
            observed.add(_phase_at(h))
        # All phases should appear with sunrise=7, sunset=19
        assert observed == ALL_VALID_PHASES


# ---------------------------------------------------------------------------
# Day-cycle info via get_day_cycle_info
# ---------------------------------------------------------------------------

class TestDayCycleInfo:
    def test_get_day_cycle_info_returns_phase(self):
        m = _make_model()
        dt = datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc)
        info = m.get_day_cycle_info(dt)
        assert "phase" in info
        assert info["phase"] in ALL_VALID_PHASES

    def test_phase_changes_across_day(self):
        m = _make_model()
        phases = []
        for hour in range(24):
            dt = datetime(2026, 6, 15, hour, 0, tzinfo=timezone.utc)
            info = m.get_day_cycle_info(dt)
            phases.append(info["phase"])
        assert len(set(phases)) >= 6


# ---------------------------------------------------------------------------
# Weather model stepping
# ---------------------------------------------------------------------------

class TestWeatherStep:
    def test_step_returns_valid_state(self):
        m = _make_model()
        dt = datetime(2026, 3, 1, 12, 0)
        result = m.step(dt)
        assert result in m.states

    def test_step_many_times_stays_stable(self):
        """Run 100 steps – weather should not change every single tick."""
        m = _make_model()
        dt = datetime(2026, 3, 1, 8, 0)
        states = []
        for i in range(100):
            dt += timedelta(minutes=30)
            states.append(m.step(dt))
        changes = sum(1 for a, b in zip(states, states[1:]) if a != b)
        assert changes < 60, f"Too many weather changes: {changes}/99"

    def test_weather_details(self):
        m = _make_model()
        dt = datetime(2026, 3, 1, 14, 0)
        m.step(dt)
        d = m.get_details()
        assert "weather" in d
        assert "temperature_c" in d
        assert "humidity" in d


# ---------------------------------------------------------------------------
# Phase category helpers
# ---------------------------------------------------------------------------

class TestPhaseCategoryHelpers:
    def test_night_phases(self):
        assert WeatherModel._is_night_phase("night") is True
        assert WeatherModel._is_night_phase("early-night") is True
        assert WeatherModel._is_night_phase("deep-night") is True
        assert WeatherModel._is_night_phase("pre-dawn") is True
        assert WeatherModel._is_night_phase("midnight") is True
        assert WeatherModel._is_night_phase("evening") is True
        assert WeatherModel._is_night_phase("noon") is False
        assert WeatherModel._is_night_phase("dawn") is False
        assert WeatherModel._is_night_phase("early-morning") is False

    def test_twilight_phases(self):
        assert WeatherModel._is_twilight_phase("dawn") is True
        assert WeatherModel._is_twilight_phase("dusk") is True
        assert WeatherModel._is_twilight_phase("night") is False
        assert WeatherModel._is_twilight_phase("noon") is False

    def test_day_phases(self):
        for p in ("early-morning", "mid-morning", "late-morning", "noon",
                   "early-afternoon", "mid-afternoon", "late-afternoon"):
            assert p in WeatherModel._DAY_PHASES
        for p in ("dawn", "dusk", "night", "midnight", "evening"):
            assert p not in WeatherModel._DAY_PHASES


# ---------------------------------------------------------------------------
# Weather phase exclusion rules: sunny & clear_night
# ---------------------------------------------------------------------------

class TestWeatherPhaseExclusion:
    """Sunny should never appear in night phases; clear_night never in day/twilight."""

    def _run_steps_at_hour(self, hour: float, n: int = 200):
        """Step the model n times at a fixed hour, return set of weather states."""
        m = _make_model()
        dt = datetime(2026, 6, 15, int(hour), int((hour % 1) * 60))
        seen = set()
        for _ in range(n):
            m.step(dt)
            seen.add(m.current)
        return seen, m

    def test_no_sunny_at_night(self):
        """At 02:00 (deep-night) the model should never produce 'sunny'."""
        seen, _ = self._run_steps_at_hour(2.0, 300)
        assert "sunny" not in seen, f"sunny appeared at 02:00: {seen}"

    def test_no_clear_night_at_noon(self):
        """At 12:00 (noon) the model should never produce 'clear_night'."""
        seen, _ = self._run_steps_at_hour(12.0, 300)
        assert "clear_night" not in seen, f"clear_night appeared at 12:00: {seen}"

    def test_no_clear_night_at_dawn(self):
        """At 07:00 (dawn/twilight) the model should never produce 'clear_night'."""
        seen, _ = self._run_steps_at_hour(7.0, 300)
        assert "clear_night" not in seen, f"clear_night appeared at dawn: {seen}"

    def test_no_sunny_at_midnight(self):
        """At 00:00 (midnight) the model should never produce 'sunny'."""
        seen, _ = self._run_steps_at_hour(0.0, 300)
        assert "sunny" not in seen, f"sunny appeared at midnight: {seen}"


# ---------------------------------------------------------------------------
# Boundary / edge-case tests
# ---------------------------------------------------------------------------

class TestBoundaryShortDay:
    """When sunrise and sunset are very close, the 'day' is extremely short.
    E.g. sunrise=11:30, sunset=12:30 → only 1h of daylight → dawn/dusk may overlap noon."""

    def test_all_minutes_valid_very_short_day(self):
        """Even with a 1-hour day every minute must return a valid phase."""
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=11.5, sunset=12.5)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h with very short day"
            )

    def test_mostly_night_phases_very_short_day(self):
        """With sunrise=11:30 sunset=12:30 most hours should be night-category."""
        night_count = 0
        for minute in range(1440):
            h = minute / 60.0
            p = _phase_at(h, sunrise=11.5, sunset=12.5)
            if WeatherModel._is_night_phase(p):
                night_count += 1
        # More than 75% of the day should be classified as night
        assert night_count > 1080, f"Only {night_count}/1440 minutes are night"


class TestBoundaryShortNight:
    """Sunrise very early, sunset very late → very short night.
    E.g. sunrise=01:00, sunset=23:00 → only 2h of night."""

    def test_all_minutes_valid_very_short_night(self):
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=1.0, sunset=23.0)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h with very short night"
            )

    def test_mostly_day_phases_very_short_night(self):
        day_twi_count = 0
        for minute in range(1440):
            h = minute / 60.0
            p = _phase_at(h, sunrise=1.0, sunset=23.0)
            if p in WeatherModel._DAY_PHASES or WeatherModel._is_twilight_phase(p):
                day_twi_count += 1
        # More than 75% of minutes should be day or twilight
        assert day_twi_count > 1080, f"Only {day_twi_count}/1440 day/twilight minutes"


class TestBoundaryNonIntegerDivision:
    """When a segment has a length not evenly divisible by 3 (morning, afternoon,
    evening) the phase must still cover every minute without gaps."""

    def test_non_integer_morning_length(self):
        """sunrise=06:47, sunset=19:13 → dawn_end=07:17, noon_start=11:30
        → morning=253 min, 253/3=84.333... min."""
        sr = 6 + 47 / 60.0  # 6.783...
        ss = 19 + 13 / 60.0  # 19.2166...
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=sr, sunset=ss)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h (non-integer morning)"
            )

    def test_non_integer_evening_length(self):
        """sunrise=05:11, sunset=20:07 → odd dusk_end/midnight_start span."""
        sr = 5 + 11 / 60.0
        ss = 20 + 7 / 60.0
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=sr, sunset=ss)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h (non-integer evening)"
            )


class TestBoundaryOverlappingWindows:
    """When dawn/dusk overlap noon or midnight windows, the fixed-width windows
    (noon, midnight) take priority and produce valid results."""

    def test_dawn_overlaps_noon(self):
        """sunrise=12:00 → dawn is 11:30-12:30, overlaps noon 11:30-12:30.
        noon is checked first, so 12:00 should be noon."""
        assert _phase_at(12.0, sunrise=12.0, sunset=20.0) == "noon"

    def test_dusk_overlaps_midnight(self):
        """sunset=0:00 → dusk is 23:30-00:30, overlaps midnight.
        midnight is checked first, so 0:0 should be midnight."""
        assert _phase_at(0.0, sunrise=6.0, sunset=0.0) == "midnight"

    def test_all_valid_sunrise_equals_10(self):
        """sunrise=10:00, sunset=14:00 → cramped daytime."""
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=10.0, sunset=14.0)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h (sunrise=10, sunset=14)"
            )


class TestBoundaryEqualSunriseSunset:
    """Degenerate case where sunrise == sunset (zero-length daylight)."""

    def test_sunrise_equals_sunset(self):
        for minute in range(1440):
            h = minute / 60.0
            phase = _phase_at(h, sunrise=12.0, sunset=12.0)
            assert phase in ALL_VALID_PHASES, (
                f"Invalid phase '{phase}' at {h:.2f}h (sunrise=sunset=12)"
            )
