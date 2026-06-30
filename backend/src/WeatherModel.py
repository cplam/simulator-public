import random, json, os, math
from typing import Dict, List, Any
from datetime import datetime, timedelta

class WeatherModel:
    """Weather state machine with configurable parameters.

    Features:
      - Markov transitions (A)
      - Minimum duration / persistence (C)
      - Season weighting (D)
      - Rare pulse events via Poisson process (E)

    Config file: database/weather_config.json
    """

    def __init__(self, config_path: str | None = None):
        self.config_path = config_path or os.path.join('backend','database','weather_config.json')
        self.latitude_deg: float = 35.6895  # Tokyo default
        self.longitude_deg: float = 139.6917
        self.timezone_offset_minutes: int = 540  # JST (UTC+9)
        self.twilight_width: float = 1.3
        self._static_sunrise_hour: float | None = None
        self._static_sunset_hour: float | None = None
        self._day_cycle_cache: dict[str, Any] | None = None
        self._last_day_cycle_snapshot: dict[str, Any] | None = None
        self._load_config()
        self.current = random.choice(self.states)
        self.duration = 0
        self.last_step_time: datetime | None = None
        # Poisson pulse state
        self._pulse_accumulator = 0.0  # accumulate lambda over ticks
        self._cooldown = 0
        # Physical continuous variables
        self.temperature_c: float = 20.0
        self.humidity: float = 0.55  # 0-1
        # History buffer
        self.history: list[dict] = []
        self.history_cap = 500

    def _load_config(self):
        try:
            with open(self.config_path, 'r') as f:
                cfg = json.load(f)
        except Exception:
            # Fallback defaults if file missing
            cfg = {
                "states": ["sunny","cloudy","rainy","windy","clear_night"],
                "transition": {
                    "sunny": {"sunny":0.65,"cloudy":0.18,"rainy":0.07,"windy":0.05,"clear_night":0.05},
                    "cloudy": {"sunny":0.25,"cloudy":0.35,"rainy":0.2,"windy":0.1,"clear_night":0.1},
                    "rainy": {"sunny":0.12,"cloudy":0.48,"rainy":0.25,"windy":0.08,"clear_night":0.07},
                    "windy": {"sunny":0.22,"cloudy":0.4,"rainy":0.06,"windy":0.22,"clear_night":0.1},
                    "clear_night": {"sunny":0.2,"cloudy":0.35,"rainy":0.1,"windy":0.1,"clear_night":0.25}
                },
                "min_duration": {"sunny":6,"cloudy":4,"rainy":5,"windy":4,"clear_night":6},
                "season_weights": [
                    {"sunny":1.0,"cloudy":1.0,"rainy":1.1,"windy":1.1,"clear_night":0.8},
                    {"sunny":1.2,"cloudy":0.9,"rainy":0.9,"windy":0.8,"clear_night":0.6},
                    {"sunny":0.9,"cloudy":1.1,"rainy":1.0,"windy":1.0,"clear_night":1.2},
                    {"sunny":0.7,"cloudy":1.2,"rainy":0.8,"windy":1.3,"clear_night":1.4}
                ],
                "pulse": {"lambda_per_tick":0.03, "target_bias":{"windy":0.5,"rainy":0.5}, "magnitude":4.0, "cooldown_ticks":0},
                "persistence_bias": 0.6,
                "max_persistence_multiplier": 5.0
            }
        self.states: List[str] = cfg.get('states') or ["sunny","cloudy","rainy","windy"]
        self.base_transition: Dict[str, Dict[str, float]] = cfg.get('transition', {})
        self.min_duration: Dict[str,int] = cfg.get('min_duration', {})
        self.season_weights: List[Dict[str,float]] = cfg.get('season_weights', [])
        pulse_cfg = cfg.get('pulse', {})
        self.lambda_per_tick: float = float(pulse_cfg.get('lambda_per_tick', 0.03))
        self.pulse_target_bias: Dict[str,float] = pulse_cfg.get('target_bias', {"windy":0.5,"rainy":0.5})
        self.pulse_magnitude: float = float(pulse_cfg.get('magnitude', 4.0))
        self.pulse_cooldown_ticks: int = int(pulse_cfg.get('cooldown_ticks', 0))
        self.persistence_bias: float = float(cfg.get('persistence_bias', 0.45))
        self.max_persistence_multiplier: float = float(cfg.get('max_persistence_multiplier', 3.5))

        day_cfg_raw = cfg.get('day_cycle')
        day_cfg = day_cfg_raw if isinstance(day_cfg_raw, dict) else {}
        if 'latitude_deg' in day_cfg:
            try:
                self.latitude_deg = float(day_cfg['latitude_deg'])
            except (TypeError, ValueError):
                pass
        if 'longitude_deg' in day_cfg:
            try:
                self.longitude_deg = float(day_cfg['longitude_deg'])
            except (TypeError, ValueError):
                pass
        if 'timezone_offset_minutes' in day_cfg:
            try:
                self.timezone_offset_minutes = int(day_cfg['timezone_offset_minutes'])
            except (TypeError, ValueError):
                pass
        twilight_value = day_cfg.get('twilight_width')
        if twilight_value is not None:
            try:
                twilight = float(twilight_value)
            except (TypeError, ValueError):
                twilight = self.twilight_width
            self.twilight_width = max(0.0, min(6.0, twilight))
        else:
            self.twilight_width = max(0.0, min(6.0, self.twilight_width))

        self._static_sunrise_hour = None
        self._static_sunset_hour = None
        if 'sunrise_hour' in day_cfg:
            try:
                self._static_sunrise_hour = float(day_cfg['sunrise_hour']) % 24.0
            except (TypeError, ValueError):
                self._static_sunrise_hour = None
        if 'sunset_hour' in day_cfg:
            try:
                self._static_sunset_hour = float(day_cfg['sunset_hour']) % 24.0
            except (TypeError, ValueError):
                self._static_sunset_hour = None
        if (
            self._static_sunrise_hour is not None
            and self._static_sunset_hour is not None
            and math.isclose(self._static_sunrise_hour, self._static_sunset_hour, rel_tol=1e-6)
        ):
            # Prevent zero-length daylight window when overrides collide
            self._static_sunset_hour = (self._static_sunrise_hour + 12.0) % 24.0

        self._day_cycle_cache = None

    def _season_index(self, current_datetime: datetime) -> int:
        doy = int(current_datetime.strftime('%j'))  # 1..366
        return (doy // 90) % 4

    @staticmethod
    def _smoothstep(edge0: float, edge1: float, x: float) -> float:
        if edge0 == edge1:
            return 1.0 if x >= edge1 else 0.0
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    def _to_local_datetime(self, dt: datetime) -> datetime:
        if dt.tzinfo is not None:
            return dt.replace(tzinfo=None)
        return dt

    @staticmethod
    def _format_clock(minutes: float) -> str:
        total_minutes = int(round(minutes)) % (24 * 60)
        hours = (total_minutes // 60) % 24
        mins = total_minutes % 60
        return f"{hours:02d}:{mins:02d}"

    def _get_day_cycle_components(self, local_dt: datetime) -> Dict[str, float]:
        key = (local_dt.year, local_dt.timetuple().tm_yday)
        if self._day_cycle_cache and self._day_cycle_cache.get('key') == key:
            return {
                "sunrise_minutes": self._day_cycle_cache["sunrise_minutes"],
                "sunset_minutes": self._day_cycle_cache["sunset_minutes"],
                "solar_noon_minutes": self._day_cycle_cache["solar_noon_minutes"],
                "day_length_minutes": self._day_cycle_cache["day_length_minutes"],
            }

        day_of_year = local_dt.timetuple().tm_yday
        lat_rad = math.radians(self.latitude_deg)
        decl = math.radians(23.44) * math.sin(math.radians((360.0 / 365.0) * (day_of_year - 81)))
        cos_omega = -math.tan(lat_rad) * math.tan(decl)
        cos_omega = max(-1.0, min(1.0, cos_omega))
        omega = math.acos(cos_omega)
        day_length_hours = (24.0 / math.pi) * omega
        day_length_minutes = day_length_hours * 60.0

        B = math.radians((360.0 / 365.0) * (day_of_year - 81))
        eot = 9.87 * math.sin(2 * B) - 7.53 * math.cos(B) - 1.5 * math.sin(B)
        standard_meridian = (self.timezone_offset_minutes / 60.0) * 15.0
        time_offset = eot + 4.0 * (self.longitude_deg - standard_meridian)
        solar_noon_minutes = 12 * 60 - time_offset

        sunrise_minutes = solar_noon_minutes - day_length_minutes / 2.0
        sunset_minutes = solar_noon_minutes + day_length_minutes / 2.0

        sunrise_minutes = sunrise_minutes % (24 * 60)
        sunset_minutes = sunset_minutes % (24 * 60)
        solar_noon_minutes = solar_noon_minutes % (24 * 60)

        components = {
            "sunrise_minutes": sunrise_minutes,
            "sunset_minutes": sunset_minutes,
            "solar_noon_minutes": solar_noon_minutes,
            "day_length_minutes": day_length_minutes,
        }
        self._day_cycle_cache = {"key": key, **components}
        return components

    def _apply_static_day_cycle_shift(
        self,
        sunrise_minutes: float,
        sunset_minutes: float,
        solar_noon_minutes: float,
    ) -> tuple[float, float, float]:
        if self._static_sunrise_hour is None or self._static_sunset_hour is None:
            return sunrise_minutes, sunset_minutes, solar_noon_minutes
        dynamic_mid = ((sunrise_minutes + sunset_minutes) / 2.0) % (24 * 60)
        override_mid = ((self._static_sunrise_hour + self._static_sunset_hour) / 2.0) * 60.0
        offset = override_mid - dynamic_mid
        sunrise = (sunrise_minutes + offset) % (24 * 60)
        sunset = (sunset_minutes + offset) % (24 * 60)
        solar_noon = (solar_noon_minutes + offset) % (24 * 60)
        return sunrise, sunset, solar_noon

    @staticmethod
    def _wrap_hour(value: float) -> float:
        v = value % 24.0
        return v if v >= 0 else v + 24.0

    # Phase category helpers for weather transition logic
    _NIGHT_PHASES = frozenset({
        "evening", "early-night", "night", "midnight",
        "deep-night", "pre-dawn",
    })
    _TWILIGHT_PHASES = frozenset({"dawn", "dusk"})
    _DAY_PHASES = frozenset({
        "early-morning", "mid-morning", "late-morning",
        "noon",
        "early-afternoon", "mid-afternoon", "late-afternoon",
    })

    @classmethod
    def _is_night_phase(cls, phase: str) -> bool:
        return phase in cls._NIGHT_PHASES

    @classmethod
    def _is_twilight_phase(cls, phase: str) -> bool:
        return phase in cls._TWILIGHT_PHASES

    def _classify_day_phase(
        self,
        hour: float,
        sunrise_hour: float,
        sunset_hour: float,
        twilight: float,
    ) -> str:
        """Return a granular day phase label.

        Phases:
          dawn            : ±30 min of sunrise
          early-morning   : 1st third of dawn_end → noon_start
          mid-morning     : 2nd third
          late-morning    : 3rd third
          noon            : 12:00 (±30 min window)
          early-afternoon : 1st third of noon_end → dusk_start
          mid-afternoon   : 2nd third
          late-afternoon  : 3rd third
          dusk            : ±30 min of sunset
          evening         : 1st third of dusk_end → midnight_start
          early-night     : 2nd third
          night           : 3rd third
          midnight        : 00:00 (±30 min window)
          deep-night      : 1st half of midnight_end → dawn_start
          pre-dawn        : 2nd half of midnight_end → dawn_start
        """
        h = self._wrap_hour(hour)

        # Convert everything to minutes for easier arithmetic
        h_m = h * 60.0
        sr_m = self._wrap_hour(sunrise_hour) * 60.0
        ss_m = self._wrap_hour(sunset_hour) * 60.0

        # Dawn / dusk are ±30 min of sunrise / sunset
        dawn_start_m = (sr_m - 30.0) % 1440.0
        dawn_end_m = (sr_m + 30.0) % 1440.0
        dusk_start_m = (ss_m - 30.0) % 1440.0
        dusk_end_m = (ss_m + 30.0) % 1440.0
        # Noon and midnight are ±30 min windows
        noon_start_m = (720.0 - 30.0) % 1440.0   # 11:30
        noon_end_m = (720.0 + 30.0) % 1440.0     # 12:30
        midnight_start_m = (1440.0 - 30.0) % 1440.0  # 23:30
        midnight_end_m = 30.0                         # 00:30

        def _in(start: float, end: float) -> bool:
            """Check if h_m is within [start, end) on a 1440-min circle."""
            s = start % 1440.0
            e = end % 1440.0
            if s <= e:
                return s <= h_m < e
            return h_m >= s or h_m < e

        def _span(start: float, end: float) -> float:
            """Circular distance from start to end on a 1440-min clock."""
            return (end - start) % 1440.0

        # ---- Fixed-width windows (checked first) ----
        if _in(noon_start_m, noon_end_m):
            return "noon"
        if _in(midnight_start_m, midnight_end_m):
            return "midnight"
        if _in(dawn_start_m, dawn_end_m):
            return "dawn"
        if _in(dusk_start_m, dusk_end_m):
            return "dusk"

        # ---- Morning: dawn_end → noon_start (three equal parts) ----
        morning_len = _span(dawn_end_m, noon_start_m)
        if morning_len > 0 and morning_len < 1400:
            third = morning_len / 3.0
            b0 = dawn_end_m
            b1 = (b0 + third) % 1440.0
            b2 = (b0 + 2 * third) % 1440.0
            b3 = noon_start_m
            if _in(b0, b1):
                return "early-morning"
            if _in(b1, b2):
                return "mid-morning"
            if _in(b2, b3):
                return "late-morning"

        # ---- Afternoon: noon_end → dusk_start (three equal parts) ----
        afternoon_len = _span(noon_end_m, dusk_start_m)
        if afternoon_len > 0 and afternoon_len < 1400:
            third = afternoon_len / 3.0
            b0 = noon_end_m
            b1 = (b0 + third) % 1440.0
            b2 = (b0 + 2 * third) % 1440.0
            b3 = dusk_start_m
            if _in(b0, b1):
                return "early-afternoon"
            if _in(b1, b2):
                return "mid-afternoon"
            if _in(b2, b3):
                return "late-afternoon"

        # ---- Evening / Early-night / Night: dusk_end → midnight_start (three equal parts) ----
        eve_len = _span(dusk_end_m, midnight_start_m)
        if eve_len > 0 and eve_len < 1400:
            third = eve_len / 3.0
            b0 = dusk_end_m
            b1 = (b0 + third) % 1440.0
            b2 = (b0 + 2 * third) % 1440.0
            b3 = midnight_start_m
            if _in(b0, b1):
                return "evening"
            if _in(b1, b2):
                return "early-night"
            if _in(b2, b3):
                return "night"

        # ---- Deep-night / Pre-dawn: midnight_end → dawn_start (two equal halves) ----
        dn_len = _span(midnight_end_m, dawn_start_m)
        if dn_len > 0 and dn_len < 1400:
            half = dn_len / 2.0
            b0 = midnight_end_m
            b1 = (b0 + half) % 1440.0
            b2 = dawn_start_m
            if _in(b0, b1):
                return "deep-night"
            if _in(b1, b2):
                return "pre-dawn"

        # Fallback
        return "night"

    def _daylight_fraction(
        self,
        hour: float,
        sunrise_hour: float,
        sunset_hour: float,
        twilight: float,
    ) -> float:
        sunrise = self._wrap_hour(sunrise_hour)
        sunset = self._wrap_hour(sunset_hour)
        twilight = max(0.0, twilight)
        h = self._wrap_hour(hour)
        if sunrise >= sunset:
            sunset += 24.0
            if h < sunrise:
                h += 24.0
        else:
            if h < sunrise:
                h += 24.0
        day_start = sunrise
        day_end = sunset
        if twilight <= 0.0:
            return 1.0 if day_start <= h < day_end else 0.0
        ramp_in_start = day_start - twilight
        ramp_in_end = day_start + twilight
        ramp_out_start = day_end - twilight
        ramp_out_end = day_end + twilight
        if h < ramp_in_start or h >= ramp_out_end:
            return 0.0
        if h < ramp_in_end:
            return self._smoothstep(ramp_in_start, ramp_in_end, h)
        if h < ramp_out_start:
            return 1.0
        return 1.0 - self._smoothstep(ramp_out_start, ramp_out_end, h)

    def _compute_day_cycle_info_local(self, local_dt: datetime) -> Dict[str, Any]:
        components = self._get_day_cycle_components(local_dt)
        sunrise_minutes = components["sunrise_minutes"]
        sunset_minutes = components["sunset_minutes"]
        solar_noon_minutes = components["solar_noon_minutes"]

        sunrise_minutes, sunset_minutes, solar_noon_minutes = self._apply_static_day_cycle_shift(
            sunrise_minutes,
            sunset_minutes,
            solar_noon_minutes,
        )

        sunrise_hour = sunrise_minutes / 60.0
        sunset_hour = sunset_minutes / 60.0
        solar_noon_hour = solar_noon_minutes / 60.0
        hour = local_dt.hour + local_dt.minute / 60.0 + local_dt.second / 3600.0
        daylight_fraction = self._daylight_fraction(hour, sunrise_hour, sunset_hour, self.twilight_width)
        phase = self._classify_day_phase(hour, sunrise_hour, sunset_hour, self.twilight_width)

        midnight = local_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        sunrise_local_dt = midnight + timedelta(minutes=sunrise_minutes)
        sunset_local_dt = midnight + timedelta(minutes=sunset_minutes)
        solar_noon_local_dt = midnight + timedelta(minutes=solar_noon_minutes)

        info = {
            "phase": phase,
            "daylight_fraction": daylight_fraction,
            "sunrise_local": self._format_clock(sunrise_minutes),
            "sunset_local": self._format_clock(sunset_minutes),
            "solar_noon_local": self._format_clock(solar_noon_minutes),
            "sunrise_hour": sunrise_hour,
            "sunset_hour": sunset_hour,
            "solar_noon_hour": solar_noon_hour,
            "sunrise_minutes": sunrise_minutes,
            "sunset_minutes": sunset_minutes,
            "solar_noon_minutes": solar_noon_minutes,
            "daylight_minutes": components["day_length_minutes"],
            "twilight_width_minutes": self.twilight_width * 60.0,
            "latitude_deg": self.latitude_deg,
            "longitude_deg": self.longitude_deg,
            "sunrise_local_iso": sunrise_local_dt.isoformat(),
            "sunset_local_iso": sunset_local_dt.isoformat(),
            "solar_noon_local_iso": solar_noon_local_dt.isoformat(),
        }
        self._last_day_cycle_snapshot = info
        return info

    def get_day_cycle_info(self, when: datetime | None = None) -> Dict[str, Any]:
        reference = when or self.last_step_time or datetime.now()
        local_dt = self._to_local_datetime(reference)
        info = self._compute_day_cycle_info_local(local_dt)
        info = dict(info)
        info["reference_time_iso"] = reference.isoformat()
        return info

    def _phase_fallback_state(self, phase: str) -> str:
        if self._is_night_phase(phase):
            if "clear_night" in self.states:
                return "clear_night"
            return "cloudy" if "cloudy" in self.states else self.states[0]
        if self._is_twilight_phase(phase) or phase in self._DAY_PHASES:
            if "sunny" in self.states:
                return "sunny"
            return "cloudy" if "cloudy" in self.states else self.states[0]
        return self.states[0]

    def _enforce_phase_state(self, state: str, phase: str) -> str:
        if state == "sunny" and self._is_night_phase(phase):
            return self._phase_fallback_state(phase)
        if state == "clear_night" and (self._is_twilight_phase(phase) or phase in self._DAY_PHASES):
            return self._phase_fallback_state(phase)
        return state

    def step(self, current_datetime: datetime) -> str:
        """Advance one tick (call when game time advanced one unit)."""
        local_dt = self._to_local_datetime(current_datetime)
        season_idx = self._season_index(local_dt)
        season_weight = self.season_weights[season_idx] if self.season_weights else {}
        row = self.base_transition.get(self.current, {}).copy() or {s: 1/len(self.states) for s in self.states}

        # ---- Physical model (temperature / humidity evolution) ----
        hour = local_dt.hour + local_dt.minute/60.0 + local_dt.second/3600.0
        day_cycle_info = self._compute_day_cycle_info_local(local_dt)
        daylight_fraction = max(0.0, min(1.0, day_cycle_info.get("daylight_fraction", 0.0)))
        night_fraction = max(0.0, min(1.0, 1.0 - daylight_fraction))
        day_phase = day_cycle_info.get("phase", "day")
        sunrise_hour = day_cycle_info.get("sunrise_hour", 6.0)
        # Seasonal baseline temps (°C)
        season_temp_baseline = [18, 28, 20, 10]
        season_humidity_target = [0.66, 0.56, 0.61, 0.72]
        base_t = season_temp_baseline[season_idx % 4]
        daily_amp = 6  # amplitude of daily sinus
        # Sinus (peak mid-afternoon ~ 15:00) shift -3h => phase adjust
        daily_cycle = math.sin(((hour-15)/24.0)*2*math.pi)
        target_temp = base_t + daily_cycle * daily_amp
        # Mean reversion for temperature
        self.temperature_c += 0.25*(target_temp - self.temperature_c) + random.uniform(-0.3,0.3)
        # Humidity mean reversion with diurnal + weather influence
        target_h = season_humidity_target[season_idx % 4]
        # High humidity around dawn, lowest mid-afternoon
        diurnal_h = math.cos(((hour - (sunrise_hour - 1.5)) / 24.0) * 2.0 * math.pi) * 0.08
        target_h += diurnal_h
        state_bias = {
            'rainy': 0.14,
            'cloudy': 0.05,
            'sunny': -0.07,
            'windy': -0.08,
            'clear_night': 0.1,
        }
        target_h += state_bias.get(self.current, 0.0)
        target_h += (night_fraction - 0.35) * 0.06
        temp_gap = max(-8.0, min(8.0, target_temp - self.temperature_c))
        target_h += temp_gap * 0.01
        target_h = max(0.25, min(0.95, target_h))
        self.humidity += 0.14*(target_h - self.humidity) + random.uniform(-0.018,0.018)
        self.humidity = max(0.05, min(0.98, self.humidity))

        # Modify transition probabilities using physics
        hum = self.humidity
        temp = self.temperature_c
        # Hard phase constraints: sunny only in day/twilight, clear_night only in night
        is_night = self._is_night_phase(day_phase)
        is_twilight = self._is_twilight_phase(day_phase)
        is_day = day_phase in self._DAY_PHASES

        for k in row:
            if k == 'rainy':
                # Higher humidity strongly increases rainy weight
                row[k] *= 1.0 + max(0, hum-0.6)*2.2
            elif k == 'cloudy':
                cloud_bias = 1.0 + max(0, hum-0.5)*1.2
                if is_night:
                    cloud_bias *= 0.82
                elif is_twilight:
                    cloud_bias *= 0.92
                row[k] *= cloud_bias
            elif k == 'sunny':
                if is_night:
                    # Sunny is impossible at night
                    row[k] = 0.0
                else:
                    # High humidity suppresses sun; mild temps favor sun
                    modifier = 1.0 - max(0, hum-0.55)*0.8 + max(0, (22-temp)/40)
                    if is_twilight:
                        modifier *= 0.45
                    else:
                        modifier *= max(0.2, 1.0 - night_fraction*0.35)
                    row[k] *= max(0.05, modifier)
            elif k == 'windy':
                # Dry & temp gradients encourage windy
                dryness = 1-hum
                wind_factor = 1.0 + dryness*0.7 + abs(temp-target_temp)*0.02
                wind_phase = 1.0 - night_fraction*0.12
                if is_twilight:
                    wind_phase *= 0.92
                row[k] *= wind_factor * wind_phase
            elif k == 'clear_night':
                if is_day or is_twilight:
                    # Clear night is impossible during day / twilight
                    row[k] = 0.0
                else:
                    base = 1.0 + max(0, (18-temp)/40)
                    phase_gain = 0.18 + night_fraction*1.9
                    phase_gain *= 1.1
                    row[k] *= base * phase_gain

        # Minimum duration dampening (C)
        if self.duration < self.min_duration.get(self.current,0):
            for k in row:
                if k != self.current:
                    row[k] *= 0.05  # heavily discourage switching too soon

        # Apply season weights (D)
        for k in row:
            row[k] *= season_weight.get(k, 1.0)

        # Persistence bias to prevent rapid oscillation
        if self.current in row:
            excess = max(0, self.duration - self.min_duration.get(self.current, 0))
            stickiness = 1.0 + excess * self.persistence_bias
            if self.max_persistence_multiplier > 0:
                stickiness = min(stickiness, self.max_persistence_multiplier)
            row[self.current] *= stickiness

        # Poisson pulse accumulation; when accumulator exceeds exp threshold trigger event
        if self._cooldown <= 0:
            self._pulse_accumulator += self.lambda_per_tick
            # Probability of >=1 event for Poisson with mean lambda_accum = 1 - e^-λ
            p_event = 1 - math.exp(-self._pulse_accumulator)
            if random.random() < p_event:
                # choose target based on bias distribution
                targets = list(self.pulse_target_bias.keys())
                weights = [self.pulse_target_bias[t] for t in targets]
                totalw = sum(weights) or 1
                rpick = random.random()*totalw
                acc=0
                chosen = targets[0]
                for t,w in zip(targets,weights):
                    acc+=w
                    if rpick<=acc:
                        chosen = t; break
                for k in row:
                    if k == chosen:
                        row[k] *= self.pulse_magnitude
                    else:
                        row[k] *= 0.6
                self._pulse_accumulator = 0.0
                self._cooldown = self.pulse_cooldown_ticks
        else:
            self._cooldown -= 1

        # Normalize
        total = sum(row.values()) or 1.0
        for k in row:
            row[k] /= total

        # Weighted random choice
        r = random.random()
        cumulative = 0.0
        next_state = self.current
        for k, p in row.items():
            cumulative += p
            if r <= cumulative:
                next_state = k
                break

        next_state = self._enforce_phase_state(next_state, day_phase)

        if next_state == self.current:
            self.duration += 1
        else:
            self.current = next_state
            self.duration = 0
        self.last_step_time = current_datetime
        self._record_history(current_datetime)
        return self.current

    def force_set(self, state: str, when: datetime | None = None):
        if state not in self.states:
            raise ValueError(f"Unsupported weather: {state}")
        self.current = state
        self.duration = 0
        self._cooldown = 0
        self._pulse_accumulator = 0.0
        self._record_history(when or datetime.now())

    def get(self, when: datetime | None = None) -> str:
        reference = when or self.last_step_time or datetime.now()
        local_dt = self._to_local_datetime(reference)
        day_phase = self._compute_day_cycle_info_local(local_dt).get("phase", "day")
        return self._enforce_phase_state(self.current, day_phase)

    def get_details(self, when: datetime | None = None) -> dict:
        return {
            "weather": self.get(when),
            "temperature_c": round(self.temperature_c,2),
            "humidity": round(self.humidity,3)
        }

    def _record_history(self, current_datetime: datetime):
        item = {
            "time": current_datetime.isoformat(timespec='minutes'),
            "weather": self.current,
            "temperature_c": round(self.temperature_c,2),
            "humidity": round(self.humidity,3)
        }
        self.history.append(item)
        if len(self.history) > self.history_cap:
            self.history = self.history[-self.history_cap:]

    def reload(self):
        self._load_config()
        # Do not reset current weather, but reset pulse accumulation so new config applies cleanly
        self._pulse_accumulator = 0.0
        self._cooldown = 0
        self._last_day_cycle_snapshot = None
