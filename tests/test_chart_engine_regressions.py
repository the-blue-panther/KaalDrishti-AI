from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
import swisseph as swe
from pydantic import ValidationError

from chart_engine.angle_utils import angular_distance, normalize_deg, partition_index
from chart_engine.models import PlanetName, RawAstronomicalState
from chart_engine.coordinate_transformer import CoordinateTransformer
from chart_engine.navatara import _tara_number
from chart_engine.kp_system import KPSystem
from chart_engine.jaimini_system import JaiminiSystem
from chart_engine.jaimini_chara_dasha import JaiminiCharaDasha
from chart_engine.models import ZodiacSign
from chart_engine.shadbala import Planet as ShadbalaPlanet, ShadbalaEngine
from chart_engine.astrological_derivation import AstrologicalDerivation
from chart_engine.time_converter import TimeConverter
from chart_engine.additional_dashas import DashaSandhiAnalyzer
from chart_engine.ashtottari_dasha import AshtottariDasha
from chart_engine.yogini_dasha import YoginiDasha


def test_angle_normalization_and_wrap_boundaries():
    assert normalize_deg(360.0) == 0.0
    assert normalize_deg(-1e-17) == 0.0
    assert normalize_deg(720.0) == 0.0
    assert partition_index(120.0, 360.0, 108, wrap=True) == 36
    assert partition_index(359.99999999999994, 360.0, 108, wrap=True) == 107
    assert partition_index(360.0, 360.0, 108, wrap=True) == 0
    assert angular_distance(359.0, 1.0) == pytest.approx(2.0)


def test_raw_state_rejects_invalid_longitude_and_nonfinite_values():
    with pytest.raises(ValidationError):
        RawAstronomicalState(
            planet_id=swe.SUN, name=PlanetName.SUN,
            longitude_ecliptic=360.0, latitude=0.0, speed=1.0,
        )
    with pytest.raises(ValidationError):
        RawAstronomicalState(
            planet_id=swe.SUN, name=PlanetName.SUN,
            longitude_ecliptic=10.0, latitude=0.0, speed=float("nan"),
        )


def test_coordinate_transformer_120_degrees_is_magha_pada_one():
    raw = RawAstronomicalState(
        planet_id=swe.SUN, name=PlanetName.SUN,
        longitude_ecliptic=120.0, latitude=0.0, speed=0.9,
    )
    position = CoordinateTransformer.transform_to_astrological({PlanetName.SUN: raw})[PlanetName.SUN]
    assert position.sign.value == "Leo"
    assert position.nakshatra_index == 9
    assert position.nakshatra_pada == 1
    assert position.house_number is None


def test_navatara_tara_cycle_repeats_every_nine_nakshatras():
    assert [_tara_number(i, 0) for i in range(27)] == [1,2,3,4,5,6,7,8,9] * 3


def test_kp_sub_lord_handles_wraparound_and_nakshatra_boundary():
    zero = KPSystem.get_sub_lord(0.0)
    full = KPSystem.get_sub_lord(360.0)
    magha = KPSystem.get_sub_lord(120.0)
    assert zero.nakshatra == full.nakshatra == "Ashwini"
    assert magha.nakshatra == "Magha"
    assert magha.pada == 1


def test_jaimini_chara_karakas_include_darakaraka_and_arudha_exceptions():
    result = JaiminiSystem.calculate_chara_karakas({
        "Sun": 1.0, "Moon": 2.0, "Mars": 3.0, "Mercury": 4.0,
        "Jupiter": 5.0, "Venus": 6.0, "Saturn": 7.0,
    })
    assert any(name.endswith("(DK)") for name in result.chara_karakas)
    assert result.darakaraka == "Sun"
    assert JaiminiSystem.calculate_arudha_pada(1, 1) == 10
    assert JaiminiSystem.calculate_arudha_pada(1, 7) == 4


def test_chara_dasha_starts_at_requested_sign_and_keeps_directional_order():
    signs = {name: 0 for name in ("Mars", "Venus", "Mercury", "Moon", "Sun", "Jupiter", "Saturn")}
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    periods = JaiminiCharaDasha.calculate_chara_dasha(start, signs, start_sign=8)
    assert periods[0].sign == ZodiacSign.SAGITTARIUS.value
    assert len(periods) == 12
    assert len({p.sign for p in periods}) == 12


def test_paksha_bala_is_monotonic_for_benefic_and_malefic():
    benefic_new = ShadbalaEngine.calculate_kala_bala(
        ShadbalaPlanet.MOON, 12.0, 6.0, True, 0.0, 0.0, 2026
    )
    benefic_full = ShadbalaEngine.calculate_kala_bala(
        ShadbalaPlanet.MOON, 12.0, 6.0, True, 180.0, 0.0, 2026
    )
    malefic_new = ShadbalaEngine.calculate_kala_bala(
        ShadbalaPlanet.SUN, 12.0, 6.0, True, 0.0, 0.0, 2026
    )
    malefic_full = ShadbalaEngine.calculate_kala_bala(
        ShadbalaPlanet.SUN, 12.0, 6.0, True, 180.0, 0.0, 2026
    )
    assert benefic_full > benefic_new
    assert malefic_new > malefic_full


def test_panchang_uses_local_sunrise_weekday_and_returns_sunset(monkeypatch):
    def fake_rise_trans(start_jd, body, event_flag, geopos, flags=0):
        if event_flag == swe.CALC_RISE:
            value = 100.4 if start_jd < 100.40001 else 101.4
        else:
            value = 100.8
        return 0, (value, 0.0, 0.0, 0.0, 0.0, 0.0)

    monkeypatch.setattr(swe, "rise_trans", fake_rise_trans)
    monday_sunrise = datetime(2026, 6, 15, 4, 50, tzinfo=ZoneInfo("Asia/Kolkata"))
    monkeypatch.setattr(
        TimeConverter, "julian_day_to_local_datetime",
        staticmethod(lambda jd, tz: monday_sunrise),
    )
    result = AstrologicalDerivation.calculate_panchang(
        100.5, 10.0, 20.0, 22.57, 88.36, tz="Asia/Kolkata"
    )
    assert result["vaar_index"] == 1
    assert "Monday" in result["vaar"]
    assert result["sunrise_jd_ut"] == pytest.approx(100.4)
    assert result["sunset_jd_ut"] == pytest.approx(100.8)
    assert result["is_day_birth"] is True


def test_dasha_sandhi_reads_nested_vimshottari_periods_including_last():
    timeline = {
        "Vimshottari": {
            "Mahadashas": [
                {"lord": "A", "start_exact": "2020-01-01T00:00:00+00:00",
                 "end_exact": "2025-01-01T00:00:00+00:00"},
                {"lord": "B", "start_exact": "2025-01-01T00:00:00+00:00",
                 "end_exact": "2030-01-01T00:00:00+00:00"},
            ]
        }
    }
    result = DashaSandhiAnalyzer.analyze(
        timeline,
        datetime(1990, 1, 1, tzinfo=timezone.utc),
        datetime(2029, 12, 1, tzinfo=timezone.utc),
    )
    assert result.sandhi_periods
    assert result.sandhi_periods[0]["ending_lord"] == "B"


def test_ashtottari_group_balance_is_normalized_and_covers_cycle():
    first = AshtottariDasha._lord_and_balance(66.6666666667)
    middle = AshtottariDasha._lord_and_balance(100.0)
    assert first[0] == 0 and first[1] <= 1.0
    assert middle[0] == 0
    timeline = AshtottariDasha.calculate_dashas(
        100.0, datetime(2000, 1, 1), sun_longitude=0.0, is_day_birth=True
    )
    assert len(timeline) == 8
    assert timeline[0]["start_exact"].endswith("+00:00")
    assert sum(p["duration_years"] for p in timeline) == 108


def test_yogini_generates_three_full_cycles_with_utc_iso_boundaries():
    timeline = YoginiDasha.calculate_dashas(
        0.0, datetime(2000, 1, 1, tzinfo=timezone.utc)
    )
    assert len(timeline) == 25
    assert timeline[0]["start_exact"].endswith("+00:00")
    assert timeline[-1]["end_exact"].endswith("+00:00")



def test_engine_generates_complete_kolkata_chart_without_silent_component_crash():
    from chart_engine.engine import AstroEngine

    chart = AstroEngine().generate_chart(
        "1990-12-01 10:30:00",
        "Asia/Kolkata",
        22.5726,
        88.3639,
        reference_time_utc=datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc),
        gender="Male",
        location_name="Kolkata",
    )
    assert chart.metadata.ascendant_longitude >= 0.0
    assert chart.metadata.ascendant_longitude < 360.0
    assert chart.panchang["vaar_index"] in range(7)
    assert chart.birth.gender == "Male"
    assert chart.yogas["total_yogas"] >= 0
    assert chart.metadata.component_status["kp_system"]
    assert "additional_dashas" in chart.metadata.component_status
    assert chart.dasha_timeline["Vimshottari"]


def test_mahabhagya_day_and_night_branches():
    from chart_engine.yoga_detector import YogaDetector

    day = YogaDetector.detect_all(
        {}, planet_signs={"Sun": 0, "Jupiter": 2, "Venus": 4},
        gender="Male", is_day_birth=True,
    )
    night = YogaDetector.detect_all(
        {}, planet_signs={"Moon": 1, "Mars": 3, "Saturn": 5},
        gender="Female", is_day_birth=False,
    )
    assert any(y["name"] == "Mahabhagya Yoga" for y in day.detected_yogas)
    assert any(y["name"] == "Mahabhagya Yoga" for y in night.detected_yogas)


def test_ashtakavarga_non_aries_lagna_and_337_checksum():
    from chart_engine.ashtakavarga import AshtakavargaEngine

    positions = {
        "Sun": {"sign": 1}, "Moon": {"sign": 4}, "Mars": {"sign": 8},
        "Mercury": {"sign": 3}, "Jupiter": {"sign": 11}, "Venus": {"sign": 6},
        "Saturn": {"sign": 2},
    }
    aries = AshtakavargaEngine.calculate(positions, ascendant_house=1)
    taurus = AshtakavargaEngine.calculate(positions, ascendant_house=2)
    assert sum(aries.sarvashtakavarga.values()) == 337
    assert sum(taurus.sarvashtakavarga.values()) == 337
    assert aries.bhinnashtakavarga["Sun"] != taurus.bhinnashtakavarga["Sun"]


def test_kalachakra_emits_following_padas_and_uses_one_based_pada():
    from chart_engine.kalachakra_dasha import KalachakraDasha

    periods = KalachakraDasha.calculate(359.99, datetime(2000, 1, 1, tzinfo=timezone.utc))
    assert len(periods) > 9
    assert all(1 <= p.pada <= 4 for p in periods)
    assert all("T" in p.start_date and "T" in p.end_date for p in periods)


def test_import_all_26_chart_engine_modules():
    import importlib

    modules = [
        "models", "core_config", "time_converter", "astronomy_core",
        "coordinate_transformer", "astrological_derivation", "chart_state",
        "engine", "shadbala", "ashtakavarga", "graha_drishti", "combustion",
        "special_features", "predictive_tech", "navatara", "kp_system",
        "jaimini_system", "yoga_detector", "jaimini_chara_dasha",
        "kalachakra_dasha", "ashtottari_dasha", "additional_dashas",
        "chart_drawer", "yogini_dasha", "vimshottari_dasha", "transits",
    ]
    for module in modules:
        importlib.import_module(f"chart_engine.{module}")
