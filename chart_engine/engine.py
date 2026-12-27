# Ensures config initializes Lahiri sidereal mode strictly before any imports
from chart_engine.core_config import EPHEMERIS_LOCK, swiss_ephemeris_session
import swisseph as swe
from chart_engine.angle_utils import normalize_deg
from datetime import datetime, timezone
import math
import platform
import pytz
from chart_engine.time_converter import TimeConverter
from chart_engine.astronomy_core import AstronomyCore
from chart_engine.coordinate_transformer import CoordinateTransformer, ZODIAC_ORDER
from chart_engine.astrological_derivation import AstrologicalDerivation
from chart_engine.models import PlanetName, ZodiacSign
from chart_engine.chart_state import BirthContext, ChartMetadata, ChartState


def _ephemeris_source(raw_states, swiss_ephemeris) -> str:
    sources = set()
    for state in raw_states.values():
        flags = state.ephemeris_flags
        if flags & swiss_ephemeris.FLG_JPLEPH:
            sources.add("JPL")
        elif flags & swiss_ephemeris.FLG_SWIEPH:
            sources.add("Swiss Ephemeris")
        elif flags & swiss_ephemeris.FLG_MOSEPH:
            sources.add("Moshier")
        else:
            sources.add("unknown")
    if "unknown" in sources:
        return "mixed_or_unknown"
    if sources == {"Moshier", "Swiss Ephemeris"}:
        return "Moshier planets + Swiss Ephemeris mean node"
    return " + ".join(sorted(sources))

class AstroEngine:
    """
    The monolithic interface for Phase 5.
    Assembles Time, Astronomy, Coordinates, and Derivations into a master dictionary object.
    """
    def generate_chart(
        self,
        local_time: str,
        tz: str | None,
        lat: float,
        lon: float,
        *,
        julian_day_override: float | None = None,
        reference_time_utc: datetime | None = None,
        gender: str = "Male",
        location_name: str = "",
        seeker_name: str = "",
        node_model: str = "mean",
    ) -> ChartState:
        # One reference instant anchors every time-dependent calculation in this chart.
        calculated_at_utc = datetime.now(timezone.utc)
        if not math.isfinite(float(lat)) or not -90.0 <= float(lat) <= 90.0:
            raise ValueError("latitude must be finite and in [-90, 90]")
        if not math.isfinite(float(lon)) or not -180.0 <= float(lon) <= 180.0:
            raise ValueError("longitude must be finite and in [-180, 180]")
        if reference_time_utc is None:
            reference_time_utc = calculated_at_utc
        elif reference_time_utc.tzinfo is None or reference_time_utc.utcoffset() is None:
            raise ValueError("reference_time_utc must be timezone-aware")
        else:
            reference_time_utc = reference_time_utc.astimezone(timezone.utc)

        timezone_name = None
        if tz:
            try:
                pytz.timezone(tz)
                timezone_name = tz
            except pytz.UnknownTimeZoneError:
                if julian_day_override is None:
                    raise ValueError(f"Unknown IANA timezone: {tz}")
        elif julian_day_override is None:
            raise ValueError("An IANA timezone is required when no Julian-day override is supplied")
        stored_timezone = timezone_name or "UTC"

        # 1. Time Layer
        # Research exports may provide an authoritative UT Julian day but no
        # IANA timezone for historical local civil time. In that case accept
        # the supplied canonical instant while retaining the source timestamp
        # in BirthContext for provenance.
        jd_ut = float(julian_day_override) if julian_day_override is not None else TimeConverter.local_to_jd(local_time, timezone_name)
        if not math.isfinite(jd_ut):
            raise ValueError("Julian Day must be finite")

        # 2. Astronomy Layer (Immutable mathematical cache)
        raw_states = AstronomyCore.calculate_raw_state(jd_ut, node_mode=node_model)

        # 3. Coordinate Layer
        astrological_positions = CoordinateTransformer.transform_to_astrological(raw_states)

        # 4. Derivation Layer (Houses & Vargas)
        ascendant_sign, ascendant_lon, astrological_positions = AstrologicalDerivation.calculate_houses(jd_ut, lat, lon, astrological_positions, ZODIAC_ORDER)

        # Group Divisional Charts structurally by Varga name rather than Planet to ensure correct UI parsing
        vargas = {}
        # Pre-populate Ascendants for all D-Charts
        asc_vargas = AstrologicalDerivation.calculate_vargas(ascendant_lon, ZODIAC_ORDER)
        for v_name, v_sign in asc_vargas.items():
            if v_name not in vargas: vargas[v_name] = {}
            vargas[v_name]["Ascendant"] = v_sign

        for name, state in raw_states.items():
            planet_vargas = AstrologicalDerivation.calculate_vargas(state.longitude_ecliptic, ZODIAC_ORDER)
            for v_name, sign_val in planet_vargas.items():
                if v_name not in vargas:
                    vargas[v_name] = {}
                vargas[v_name][name.value] = sign_val

        # Assure the fundamental D1 Rashi grid is natively incorporated into the Varga container
        d1_matrix = {}
        for name, pos in astrological_positions.items():
            d1_matrix[name.value] = pos.sign.value if hasattr(pos.sign, "value") else str(pos.sign)
        d1_matrix["Ascendant"] = ascendant_sign.value
        vargas["D1_Main"] = d1_matrix

        # 5. Panchang Layer (Tithi, Paksha, Nakshatra, Vaar)
        panchang = AstrologicalDerivation.calculate_panchang(
            jd_ut,
            raw_states[PlanetName.SUN].longitude_ecliptic,
            raw_states[PlanetName.MOON].longitude_ecliptic,
            lat, lon, tz=timezone_name
        )

        # Phase 5: Chronological Dasha Calculation
        from chart_engine.vimshottari_dasha import VimshottariDasha
        from chart_engine.yogini_dasha import YoginiDasha
        from chart_engine.ashtottari_dasha import AshtottariDasha
        # All planetary positions are calculated for jd_ut. Anchor every dasha
        # timeline to that same absolute instant (UTC), including when the caller
        # supplied an authoritative Julian Day override.
        b_dt = TimeConverter.julian_day_to_utc_datetime(jd_ut)
        birth_local_dt = (
            TimeConverter.julian_day_to_local_datetime(jd_ut, timezone_name)
            if timezone_name else b_dt
        )
        reference_local_dt = (
            TimeConverter.utc_to_local_datetime(reference_time_utc, timezone_name)
            if timezone_name else reference_time_utc
        )
        vimshottari_timeline = VimshottariDasha.calculate_full_tree(raw_states[PlanetName.MOON].longitude_ecliptic, b_dt)
        yogini_timeline = YoginiDasha.calculate_dashas(raw_states[PlanetName.MOON].longitude_ecliptic, b_dt)
        ashtottari_timeline = AshtottariDasha.calculate_dashas(
            raw_states[PlanetName.MOON].longitude_ecliptic, b_dt,
            sun_longitude=raw_states[PlanetName.SUN].longitude_ecliptic,
            is_day_birth=panchang.get("is_day_birth"),
        )

        dasha_timeline = {
            "Vimshottari": vimshottari_timeline,
            "Yogini": yogini_timeline,
            "Ashtottari": ashtottari_timeline
        }

        # Phase 5b: Priority 2 — Additional Dasha Systems
        from chart_engine.jaimini_chara_dasha import JaiminiCharaDasha
        from chart_engine.kalachakra_dasha import KalachakraDasha
        from chart_engine.additional_dashas import AdditionalDashaSystems, DashaSandhiAnalyzer

        optional_dasha_status = {}

        # Extract planet sign indices for sign-based dashas
        planet_signs = {}
        for name, pos in astrological_positions.items():
            sign_str = pos.sign.value if hasattr(pos.sign, "value") else str(pos.sign)
            try:
                sign_idx = ZODIAC_ORDER.index(ZodiacSign(sign_str))
            except ValueError as exc:
                raise ValueError(f"Unknown zodiac sign for {name.value}: {sign_str}") from exc
            planet_signs[name.value] = sign_idx

        asc_sign_idx = list(ZodiacSign).index(ZodiacSign(ascendant_sign.value)) if hasattr(ascendant_sign, "value") else 0
        moon_lon = raw_states[PlanetName.MOON].longitude_ecliptic

        # Jaimini Chara Dasha
        try:
            chara_timeline = JaiminiCharaDasha.calculate_chara_dasha(b_dt, planet_signs, (asc_sign_idx + 8) % 12)
            dasha_timeline["Jaimini_Chara"] = [p.to_dict() for p in chara_timeline]
            optional_dasha_status["jaimini_dasha"] = "calculated; experimental; sequence/reference validation pending"
        except Exception as exc:
            dasha_timeline["Jaimini_Chara"] = []
            optional_dasha_status["jaimini_dasha"] = f"calculation_failed:{type(exc).__name__}"

        # Kalachakra Dasha
        try:
            kalachakra_timeline = KalachakraDasha.calculate(moon_lon, b_dt)
            dasha_timeline["Kalachakra"] = [p.to_dict() for p in kalachakra_timeline]
            optional_dasha_status["kalachakra_dasha"] = "calculated; experimental; external validation pending"
        except Exception as exc:
            dasha_timeline["Kalachakra"] = []
            optional_dasha_status["kalachakra_dasha"] = f"calculation_failed:{type(exc).__name__}"

        # All Additional Dasha Systems (8 systems)
        try:
            additional = AdditionalDashaSystems.calculate_all(b_dt, moon_lon, asc_sign_idx, planet_signs)
            for sys_name, periods in additional.items():
                dasha_timeline[sys_name] = [p.to_dict() for p in periods]
            optional_dasha_status["additional_dashas"] = "experimental_placeholder; no unverified timelines emitted"
            optional_dasha_status.update(AdditionalDashaSystems.component_status())
        except Exception as exc:
            optional_dasha_status["additional_dashas"] = f"calculation_failed:{type(exc).__name__}"

        # Dasha Sandhi Analysis
        try:
            sandhi_result = DashaSandhiAnalyzer.analyze(dasha_timeline, b_dt, reference_time_utc)
            dasha_timeline["dasha_sandhi"] = sandhi_result.to_dict()
            optional_dasha_status["dasha_sandhi"] = "calculated"
        except Exception as exc:
            dasha_timeline["dasha_sandhi"] = {"sandhi_periods": [], "critical_periods": []}
            optional_dasha_status["dasha_sandhi"] = f"calculation_failed:{type(exc).__name__}"

        # Phase 6: Transit Overlays
        from chart_engine.transits import TransitEngine
        transit_snapshot = TransitEngine.get_current_transit_snapshot(reference_time_utc, node_mode=node_model)
        current_transits = transit_snapshot["signs"]
        transit_longitudes = transit_snapshot["longitudes"]
        natal_ascendant_index = ZODIAC_ORDER.index(ascendant_sign)
        current_transit_houses = {
            planet: (ZODIAC_ORDER.index(ZodiacSign(sign)) - natal_ascendant_index) % 12 + 1
            for planet, sign in current_transits.items()
        }
        query_panchang = AstrologicalDerivation.calculate_panchang(
            transit_snapshot["julian_day_ut"],
            transit_longitudes["Sun"],
            transit_longitudes["Moon"],
            lat, lon, tz=timezone_name,
        )

        # Phase 7: Uncertainty Quantification (Monte Carlo +/- 5 mins).
        # Keep the process-global sidereal mode protected during each batch.
        jd_minus_5 = jd_ut - (5.0 / 1440.0)
        jd_plus_5 = jd_ut + (5.0 / 1440.0)
        with swiss_ephemeris_session(swe.SIDM_LAHIRI):
            _cusps_minus, ascmc_minus = swe.houses_ex(
                jd_minus_5, lat, lon, b'W', swe.FLG_SIDEREAL
            )
            _cusps_plus, ascmc_plus = swe.houses_ex(
                jd_plus_5, lat, lon, b'W', swe.FLG_SIDEREAL
            )
        asc_lon_minus = normalize_deg(ascmc_minus[0])
        asc_sign_minus = ZODIAC_ORDER[int(asc_lon_minus // 30.0)]
        d9_minus = AstrologicalDerivation.calculate_vargas(asc_lon_minus, ZODIAC_ORDER).get("D9_Navamsha", "")
        asc_lon_plus = normalize_deg(ascmc_plus[0])
        asc_sign_plus = ZODIAC_ORDER[int(asc_lon_plus // 30.0)]
        d9_plus = AstrologicalDerivation.calculate_vargas(asc_lon_plus, ZODIAC_ORDER).get("D9_Navamsha", "")

        d1_stable = (asc_sign_minus == ascendant_sign) and (asc_sign_plus == ascendant_sign)
        d9_stable = (d9_minus == vargas.get("D9_Navamsha", {}).get("Ascendant")) and (d9_plus == vargas.get("D9_Navamsha", {}).get("Ascendant"))

        uncertainty_score = 0.0
        if not d1_stable: uncertainty_score += 0.6
        if not d9_stable: uncertainty_score += 0.4

        # Phase 8: Shadbala (6-fold Planetary Strength) — NEW
        from chart_engine.shadbala import ShadbalaEngine
        planet_lons = {name.value: pos.longitude_ecliptic for name, pos in raw_states.items()}
        planet_speeds = {name.value: state.speed for name, state in raw_states.items()}
        retro_status = {name.value: pos.is_retrograde for name, pos in astrological_positions.items()}
        birth_time_hours = birth_local_dt.hour + birth_local_dt.minute / 60.0 + birth_local_dt.second / 3600.0
        sunrise_jd_ut = panchang.get("sunrise_jd_ut")
        sunset_jd_ut = panchang.get("sunset_jd_ut")
        if sunrise_jd_ut is not None:
            sunrise_local_dt = (
                TimeConverter.julian_day_to_local_datetime(sunrise_jd_ut, timezone_name)
                if timezone_name else TimeConverter.julian_day_to_utc_datetime(sunrise_jd_ut)
            )
            sunrise_hours = sunrise_local_dt.hour + sunrise_local_dt.minute / 60.0 + sunrise_local_dt.second / 3600.0
        else:
            sunrise_hours = 6.0
        is_day_birth = bool(panchang.get("is_day_birth"))
        shadbala_results = ShadbalaEngine.calculate_all(
            planet_longitudes=planet_lons,
            ascendant_lon=ascendant_lon,
            vargas=vargas,
            planet_speeds=planet_speeds,
            retrograde_status=retro_status,
            birth_time_hours=birth_time_hours,
            sunrise_hours=sunrise_hours,
            is_day_birth=is_day_birth,
            year=birth_local_dt.year,
            tithi_index=panchang.get("tithi_index", 0),
        )
        shadbala_summary = ShadbalaEngine.get_strength_summary(shadbala_results)
        shadbala_data = {k: v.to_dict() for k, v in shadbala_results.items()}

        # Phase 9: Ashtakavarga (8-fold Point System) — NEW
        from chart_engine.ashtakavarga import AshtakavargaEngine
        # Ashtakavarga's fixed lordship pairs are zodiac-sign coordinates, not
        # natal houses. Keep the traditional 1..12 indexing (Aries..Pisces).
        planet_signs_for_av = {
            name.value: int(normalize_deg(pos.longitude_ecliptic) // 30.0) + 1
            for name, pos in astrological_positions.items()
        }
        ashtakavarga_result = AshtakavargaEngine.calculate(
            planet_positions={k: {"sign": v} for k, v in planet_signs_for_av.items()},
            ascendant_house=int(normalize_deg(ascendant_lon) // 30.0) + 1
        )

        # Phase 10: Graha Drishti (Planetary Aspects) — NEW
        from chart_engine.graha_drishti import GrahaDrishtiEngine
        planet_houses_for_av = {name.value: pos.house_number for name, pos in astrological_positions.items()}
        aspect_result = GrahaDrishtiEngine.calculate_aspect_matrix(planet_houses_for_av)
        drik_bala_from_aspects = GrahaDrishtiEngine.get_drik_bala_contribution(planet_houses_for_av)

        # Phase 11: Combustion + Planetary War — NEW
        from chart_engine.combustion import CombustionEngine
        planet_lats = {name.value: state.latitude for name, state in raw_states.items()}
        combustion_result = CombustionEngine.full_analysis(
            planet_lons, retro_status, planet_latitudes=planet_lats
        )

        # Phase 12: Jaimini System (Chara Karaka, Arudha, Rashi Drishti, Argala) — NEW
        from chart_engine.jaimini_system import JaiminiSystem
        sign_lords_map = {
            "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury",
            "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury",
            "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter",
            "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter"
        }
        house_lords_for_jaimini = {}
        for h_num in range(1, 13):
            sign_name = ZODIAC_ORDER[(asc_sign_idx + h_num - 1) % 12].value
            house_lords_for_jaimini[h_num] = sign_lords_map.get(sign_name, "Unknown")
        jaimini_result = JaiminiSystem.calculate_all(
            planet_lons, planet_houses_for_av, asc_sign_idx, house_lords_for_jaimini
        )

        # Phase 13: KP System. Planet positions and Placidus cusps must
        # use the KP sidereal mode, not the chart's Lahiri positions.
        from chart_engine.kp_system import KPSystem
        kp_ayanamsa = None
        kp_cusp_longitudes = None
        kp_result = None
        kp_component_status = "unavailable"
        kp_planet_lons = dict(planet_lons)
        kp_ascendant_lon = ascendant_lon
        kp_planet_houses = dict(planet_houses_for_av)
        kp_house_lords = {}
        with swiss_ephemeris_session(swe.SIDM_LAHIRI):
            lahiri_ayanamsa = float(swe.get_ayanamsa_ut(jd_ut))
        try:
            with swiss_ephemeris_session(swe.SIDM_KRISHNAMURTI):
                kp_ayanamsa = float(swe.get_ayanamsa_ut(jd_ut))
            with swiss_ephemeris_session(swe.SIDM_KRISHNAMURTI):
                kp_cusps, kp_ascmc = swe.houses_ex(
                    jd_ut, lat, lon, b'P', swe.FLG_SIDEREAL
                )
            kp_cusp_longitudes = {
                house: normalize_deg(float(value))
                for house, value in enumerate(kp_cusps, start=1)
            }
            kp_ascendant_lon = normalize_deg(kp_ascmc[0])
            kp_planet_lons = {
                name: normalize_deg(longitude + lahiri_ayanamsa - kp_ayanamsa)
                for name, longitude in planet_lons.items()
            }
            kp_asc_sign_idx = int(kp_ascendant_lon // 30.0)
            kp_planet_houses = {
                name: ((int(longitude // 30.0) - kp_asc_sign_idx) % 12) + 1
                for name, longitude in kp_planet_lons.items()
            }
            sign_lords_map = {
                "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury",
                "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury",
                "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter",
                "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
            }
            kp_house_lords = {
                house: sign_lords_map[ZODIAC_ORDER[int(cusp // 30.0)].value]
                for house, cusp in kp_cusp_longitudes.items()
            }
            kp_result = KPSystem.calculate_all(
                kp_planet_lons, kp_planet_houses, kp_ascendant_lon,
                cusp_longitudes=kp_cusp_longitudes,
                query_datetime=reference_local_dt,
                day_of_week=query_panchang["vaar_index"],
                year=birth_local_dt.year,
                jd_ut=jd_ut,
                kp_ayanamsa=kp_ayanamsa,
                house_lords=kp_house_lords,
            )
            kp_component_status = "calculated; KP sidereal positions and Placidus cusps; reference-chart verification pending"
        except Exception as exc:
            # Do not quietly replace missing Placidus cusps with equal houses.
            kp_component_status = f"placidus_or_sidereal_unavailable:{type(exc).__name__}"
            try:
                kp_result = KPSystem.calculate_all(
                    kp_planet_lons, kp_planet_houses, kp_ascendant_lon,
                    cusp_longitudes=None,
                    query_datetime=reference_local_dt,
                    day_of_week=query_panchang["vaar_index"],
                    year=birth_local_dt.year,
                    jd_ut=jd_ut,
                    kp_ayanamsa=kp_ayanamsa,
                )
            except Exception as kp_exc:
                kp_component_status += f"; calculation_failed:{type(kp_exc).__name__}"
                kp_result = None

        # Phase 14: Vargottama Detection (D1 sign = D9 sign) — NEW
        vargottama_result = AstrologicalDerivation.detect_vargottama(vargas)

        # Phase 15: Special Features (Sade Sati, Mangal Dosha, Upagrahas, Avasthas, etc.) — NEW
        from chart_engine.special_features import SpecialFeaturesEngine
        moon_lon = raw_states[PlanetName.MOON].longitude_ecliptic
        sun_lon = raw_states[PlanetName.SUN].longitude_ecliptic
        saturn_transit_sign_idx = current_transits.get("Saturn")
        if saturn_transit_sign_idx is None:
            raise RuntimeError("Saturn transit longitude/sign missing from transit snapshot")
        saturn_sign_idx = ZODIAC_ORDER.index(ZodiacSign(saturn_transit_sign_idx))
        nakshatra_indices = {name.value: pos.nakshatra_index for name, pos in astrological_positions.items()}
        tithi_index = panchang.get("tithi_index", 0)
        special_features_result = SpecialFeaturesEngine.calculate_all(
            planet_houses_for_av, planet_lons, moon_lon, sun_lon, ascendant_lon,
            retrograde_status=retro_status, nakshatra_indices=nakshatra_indices,
            tithi_index=tithi_index, saturn_transit_sign=saturn_sign_idx,
            planet_signs={name.value: int(raw_states[name].longitude_ecliptic // 30) for name in [PlanetName.SUN, PlanetName.MOON, PlanetName.MARS, PlanetName.MERCURY, PlanetName.JUPITER, PlanetName.VENUS, PlanetName.SATURN]}
        )
        # Phase 16: Predictive & Technical Features (Varshaphala, Muhurta, Medical, Remedies, Ayanamsa) — NEW
        from chart_engine.predictive_tech import PredictiveTechEngine
        predictive_tech_result = PredictiveTechEngine.calculate_all(
            planet_lons, planet_houses_for_av, birth_local_dt, ascendant_lon,
            tithi_index=tithi_index, nak_index=nakshatra_indices.get("Moon", 0),
            vaar_index=panchang["vaar_index"], current_year=reference_local_dt.year,
        )

        # Yoga detection (including the day/night and gender branch of
        # Mahabhagya) now consumes the same canonical chart context.
        from chart_engine.yoga_detector import YogaDetector
        yoga_result = YogaDetector.detect_all(
            planet_houses_for_av,
            planet_signs=planet_signs,
            house_lords=house_lords_for_jaimini,
            aspects=aspect_result.aspect_matrix,
            combust_planets={
                name for name, combust in combustion_result.combustion_status.items()
                if combust
            },
            gender=gender,
            is_day_birth=panchang.get("is_day_birth"),
        )

        # Phase 17: Navatara Chakra (Nine-Star Compatibility Wheel) — NEW
        from chart_engine.navatara import NavataraChakra
        navatara_result = NavataraChakra.calculate(
            moon_lon=raw_states[PlanetName.MOON].longitude_ecliptic,
            planet_lons=planet_lons,
            ascendant_lon=ascendant_lon,
            transit_lons=transit_longitudes if transit_longitudes else None,
        )

        # 5. Materialize the single canonical backend state.
        # All downstream layers should consume this state or an explicit projection.
        return ChartState(
            birth=BirthContext(
                local_time=local_time,
                timezone=stored_timezone,
                latitude=lat,
                longitude=lon,
                location_name=location_name,
                gender=gender,
                seeker_name=seeker_name,
            ),
            metadata=ChartMetadata(
                calculated_at_utc=calculated_at_utc,
                reference_time_utc=reference_time_utc,
                julian_day=jd_ut,
                sidereal_mode="Lahiri",
                node_model="True Node" if node_model == "true" else "Mean Node",
                ephemeris_source=_ephemeris_source(raw_states, swe),
                ephemeris_version=str(swe.version),
                timezone_data_version=pytz.__version__,
                python_version=platform.python_version(),
                component_status={
                    "sidereal_positions": "partial_reference_verified:Delhi_Sydney_Toronto_Nairobi_cross_engine_plus_one_JPL_Mars_vector; same_Swiss_family_for_chart_fixtures",
                    "whole_sign_houses": "partial_reference_verified:three_multi_region_cross_engine_fixtures; boundary_cases_pending",
                    "divisional_charts": "partial_reference_verified:14_of_19_supported_vargas_on_Delhi_plus_D3_D9_D30_D60_in_three_historical_zone_charts; D2_convention_differs; D5_D6_D8_D11_pending",
                    "panchang": "partial_reference_verified:historical_Delhi_limb_labels_and_transition_windows; sunrise_vaar_and_karana_boundaries; multi_source_convention_matrix_pending",
                    "vimshottari": "partial_reference_verified:9_MD_81_AD_729_PD_internal_tiling_duration_and_replay_checks; one_MD_reference_with_60min_ceiling; independent_AD_PD_vectors_pending; year=365.2425d",
                    "yogini_dasha": "experimental; external validation pending",
                    "ashtottari_dasha": "approximate; exclude from reliability scoring",
                    **optional_dasha_status,
                    "ashtakavarga_bhinna_sarva": "experimental; sign_indexed; 337_checksum_only; cell_tables_unreconciled; excluded_from_reliability_and_ML",
                    "ashtakavarga_shodhana": "experimental; zero_and_planet_occupancy_rules_missing; excluded_from_reliability_and_ML",
                    "shadbala": "partial; paksha and directional drik corrected; solar-declination/temporal lord components pending",
                    "kp_system": kp_component_status,
                    "graha_drishti_strength": "BPHS discrete house-aspect strengths; dynamic benefic classification and external validation pending",
                    "combustion_and_planetary_war": "threshold_and_latitude_wiring_tested; combustion thresholds school-specific; severity_penalty heuristic",
                    "special_predictive_features": "heuristic; not outcome-validated",
                    "transits": "historically_replayable; sidereal_longitudes_and_natal_whole_sign_houses_exposed; ingress_timing_available; astrological_effect_rules_not_validated",
                    "yoga_detector": "calculated; Mahabhagya day/night branch wired; rule-by-rule external verification pending",
                    "uncertainty_score": "5-minute ascendant sensitivity only; not a probability",
                },
                ayanamsa=lahiri_ayanamsa,
                kp_ayanamsa=kp_ayanamsa,
                sunrise_jd_ut=sunrise_jd_ut,
                sunset_jd_ut=sunset_jd_ut,
                is_day_birth=panchang.get("is_day_birth"),
                drik_bala_from_aspects=drik_bala_from_aspects,
                house_system="Whole Sign",
                ascendant=ascendant_sign,
                ascendant_longitude=ascendant_lon,
                uncertainty_score=uncertainty_score,
                d1_stable_5min=d1_stable,
                d9_stable_5min=d9_stable,
            ),
            raw_astronomical_state=raw_states,
            planetary_positions=astrological_positions,
            divisional_charts=vargas,
            dasha_timeline=dasha_timeline,
            panchang=panchang,
            current_transits=current_transits,
            current_transit_longitudes=transit_longitudes,
            current_transit_latitudes=transit_snapshot["latitudes"],
            current_transit_speeds=transit_snapshot["speeds"],
            current_transit_ephemeris_flags=transit_snapshot["ephemeris_flags"],
            current_transit_houses=current_transit_houses,
            shadbala=shadbala_data,
            shadbala_summary=shadbala_summary,
            ashtakavarga=ashtakavarga_result.to_dict(),
            graha_drishti=aspect_result.to_dict(),
            combustion=combustion_result.to_dict(),
            jaimini_system=jaimini_result.to_dict(),
            kp_system=kp_result.to_dict() if kp_result is not None else {"status": kp_component_status},
            vargottama=vargottama_result,
            special_features=special_features_result.to_dict(),
            predictive_tech=predictive_tech_result.to_dict(),
            navatara_chakra=navatara_result,
            yogas=yoga_result.to_dict(),
        )

if __name__ == "__main__":
    engine = AstroEngine()
    print("Testing Central Chart Engine Initialization...")

    # Test data: Dec 1, 1990, 10:30 AM, Longitude/Latitude for London (51.5, -0.1)
    chart = engine.generate_chart("1990-12-01 10:30:00", "Europe/London", 51.5072, -0.1276)

    import json
    # print(json.dumps(chart, indent=2))

    print("\nRunning Phase 6: Semantic Feature Extraction...")
    from feature_extraction.extractor import FeatureExtractor
    features = FeatureExtractor.generate_features(chart)
    print(features.model_dump_json(indent=2))

    print("\nRunning Phase 7: Quantitative Scoring & Divisional Validation...")
    from intelligence_layer.ase import AstrologicalScoringEngine
    from intelligence_layer.dis import DivisionalIntelligenceSystem

    base_career = AstrologicalScoringEngine.score_career(features)
    final_output = DivisionalIntelligenceSystem.validate_career_d10(features, base_career, chart)

    print(json.dumps(final_output, indent=2))

    print("\nRunning Phase 8: Neo4j RAG Context Compiler...")
    from rag_bridge.graph_query_builder import RAGCompiler
    compiler = RAGCompiler()
    context_payload = compiler.fetch_all_context(features.model_dump())

    # We display a summarized version to prove it executed correctly.
    print(f"Successfully retrieved {len(context_payload['house_effects'])} Planet-House semantic paragraphs from Neo4j.")
    print(f"Dasha Evolution Layer Retrieved: {len(context_payload['dasha_effects'])} characters.")
    print(f"Master Prompt Frameworks Fetched: {len(context_payload['system_prompts'])}")

    # Show partial preview of the Sun's retrieved text dynamically mapped to its house placement.
    sun_text = context_payload['house_effects'].get('Sun', 'Not Found')
    print(f"\nExample Neo4j Yield (Sun): {sun_text[:150]}...")

    print("\nRunning Phase 9: AI Agent Master Prompt Compilation...")
    from agent_inference.core import AstroAgentCore
    agent = AstroAgentCore()

    dummy_query = "What is the primary psychological driver of my career based on my deterministic math and Neo4j context?"
    final_prompt = agent.generate_response(
        user_query=dummy_query,
        chart=chart,
        features=features.model_dump(),
        quantitative_scores=final_output,
        neo4j_context=context_payload,
    )

    print("\n--- FINAL LLM PAYLOAD PREVIEW ---")
    print(final_prompt[:1200] + "\n...[PAYLOAD TRUNCATED FOR TERMINAL DISPLAY]...")
