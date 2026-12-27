"""
KP System (कृष्णमूर्ति पद्धति) - Krishnamurti Paddhati
=============================================================

Implements the complete KP (Krishnamurti Paddhati) astrology system:

1. Sub-Lords (249 sub-divisions of Vimshottari Dasha within each star)
2. Cuspal Sub-Lords (House cusp exact sub-lord calculation)
3. Ruling Planets (Day lord, Moon star lord, Moon sign lord, Ascendant star lord)
4. KP Ayanamsa (Newcomb/Wilkins/KP ayanamsa)

Reference: KP Readers 1-6 by K.S. Krishnamurti
"""

from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
from datetime import datetime, timezone
import swisseph as swe
from chart_engine.angle_utils import normalize_deg, partition_index
from chart_engine.core_config import swiss_ephemeris_session


# Vimshottari Dasha lords (9) with their years
DASHA_LORDS = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]
DASHA_YEARS = [7, 20, 6, 10, 7, 18, 16, 19, 17]

# 27 Nakshatras
NAKSHATRAS = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni",
    "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha",
    "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta",
    "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"
]


@dataclass
class SubLord:
    """Represents a sub-lord (sub-division of a nakshatra pada)."""
    nakshatra: str
    nakshatra_index: int
    pada: int
    vimshottari_lord: str
    sub_lord: str
    sub_lord_span: float  # degrees
    sub_lord_start: float  # absolute longitude start

    def to_dict(self) -> dict:
        return {
            "nakshatra": self.nakshatra, "nakshatra_index": self.nakshatra_index,
            "pada": self.pada, "vimshottari_lord": self.vimshottari_lord,
            "sub_lord": self.sub_lord, "sub_lord_span": round(self.sub_lord_span, 4),
            "sub_lord_start": round(self.sub_lord_start, 4)
        }


@dataclass
class KPResult:
    """Complete KP system analysis."""
    # Sub-lords for all planets
    planet_sub_lords: Dict[str, SubLord]
    # Cuspal sub-lords for all 12 houses
    cuspal_sub_lords: Dict[int, SubLord]
    # Ruling planets at query time
    ruling_planets: Dict[str, str]
    # KP Ayanamsa used
    kp_ayanamsa: float | None
    # KP significators (houses signified by each planet)
    significators: Dict[str, List[int]]

    def to_dict(self) -> dict:
        return {
            "planet_sub_lords": {k: v.to_dict() for k, v in self.planet_sub_lords.items()},
            "cuspal_sub_lords": {str(k): v.to_dict() for k, v in self.cuspal_sub_lords.items()},
            "ruling_planets": self.ruling_planets,
            "kp_ayanamsa": self.kp_ayanamsa,
            "significators": self.significators,
        }


class KPSystem:
    """Complete KP (Krishnamurti Paddhati) system implementation."""

    # ================================================================
    # 1. KP AYANAMSA
    # ================================================================
    @staticmethod
    def get_kp_ayanamsa(jd_ut: float) -> float:
        """Get date-specific Krishnamurti ayanamsa from Swiss Ephemeris."""
        with swiss_ephemeris_session(swe.SIDM_KRISHNAMURTI):
            return float(swe.get_ayanamsa_ut(jd_ut))

    @staticmethod
    def convert_to_kp_sidereal(tropical_lon: float, jd_ut: float) -> float:
        """Convert a tropical longitude using the date-specific KP ayanamsa."""
        return normalize_deg(tropical_lon - KPSystem.get_kp_ayanamsa(jd_ut))

    # ================================================================
    # 2. SUB-LORDS (249 divisions of Vimshottari within each star)
    # ================================================================
    @classmethod
    def get_sub_lord(cls, longitude: float) -> SubLord:
        """Calculate a KP sub-lord with stable half-open boundary ownership."""
        longitude = normalize_deg(longitude)
        nak_idx = partition_index(longitude, 360.0, 27, wrap=True)
        absolute_pada = partition_index(longitude, 360.0, 108, wrap=True)
        pada = absolute_pada % 4
        nak_name = NAKSHATRAS[nak_idx]
        vimshottari_lord = DASHA_LORDS[nak_idx % 9]
        nak_span = 360.0 / 27.0
        nak_start = nak_idx * nak_span
        pos_in_nak = longitude - nak_start
        start_idx = nak_idx % 9

        cumulative = 0.0
        selected_idx = (start_idx + 8) % 9
        selected_span = (DASHA_YEARS[selected_idx] / sum(DASHA_YEARS)) * nak_span
        selected_start = nak_start + nak_span - selected_span
        for i in range(9):
            idx = (start_idx + i) % 9
            span = (DASHA_YEARS[idx] / sum(DASHA_YEARS)) * nak_span
            if pos_in_nak < cumulative + span or i == 8:
                selected_idx = idx
                selected_span = span
                selected_start = nak_start + cumulative
                break
            cumulative += span

        return SubLord(
            nakshatra=nak_name, nakshatra_index=nak_idx, pada=pada + 1,
            vimshottari_lord=vimshottari_lord,
            sub_lord=DASHA_LORDS[selected_idx],
            sub_lord_span=selected_span,
            sub_lord_start=selected_start,
        )

    # ================================================================
    # 3. CUSPAL SUB-LORDS
    # ================================================================
    @classmethod
    def calculate_cuspal_sub_lords(cls, cusp_longitudes: Dict[int, float]) -> Dict[int, SubLord]:
        """Calculate sub-lords for all 12 house cusps."""
        cuspal = {}
        for house_num, lon in cusp_longitudes.items():
            cuspal[house_num] = cls.get_sub_lord(lon % 360.0)
        return cuspal

    # ================================================================
    # 4. RULING PLANETS
    # ================================================================
    @classmethod
    def calculate_ruling_planets(cls, planet_longitudes: Dict[str, float],
                                  ascendant_lon: float,
                                  query_datetime: Optional[datetime] = None,
                                  day_of_week: int = 0) -> Dict[str, str]:
        """Calculate the 4 ruling planets at query time."""
        ruling = {}

                if not 0 <= int(day_of_week) <= 6:
            raise ValueError("day_of_week must be Vedic Vaar index 0..6 (Sunday=0)")
        day_lords = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
        ruling["day_lord"] = day_lords[int(day_of_week)]
        if query_datetime is not None:
            query_utc = (query_datetime.replace(tzinfo=timezone.utc)
                         if query_datetime.tzinfo is None or query_datetime.utcoffset() is None
                         else query_datetime.astimezone(timezone.utc))
            ruling["query_datetime_utc"] = query_utc.isoformat()

        # 2. Moon's star lord
        if "Moon" not in planet_longitudes:
            raise ValueError("Moon longitude required for KP ruling planets")
        moon_lon = normalize_deg(planet_longitudes["Moon"])
        moon_sub = cls.get_sub_lord(moon_lon)
        ruling["moon_star_lord"] = moon_sub.vimshottari_lord
        ruling["moon_sub_lord"] = moon_sub.sub_lord

        # 3. Moon's sign lord
        moon_sign_idx = partition_index(moon_lon, 360.0, 12, wrap=True)
        sign_lords = ["Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
                      "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter"]
        ruling["moon_sign_lord"] = sign_lords[moon_sign_idx]

        # 4. Ascendant star lord
        ascendant_lon = normalize_deg(ascendant_lon)
        asc_sign_idx = partition_index(ascendant_lon, 360.0, 12, wrap=True)
        ruling["ascendant_sign_lord"] = sign_lords[asc_sign_idx]
        asc_sub = cls.get_sub_lord(ascendant_lon)
        ruling["ascendant_star_lord"] = asc_sub.vimshottari_lord
        ruling["ascendant_sub_lord"] = asc_sub.sub_lord

        return ruling

    # ================================================================
    # 5. KP SIGNIFICATORS
    # ================================================================
    @classmethod
    def calculate_significators(
        cls,
        planet_houses: Dict[str, int],
        cuspal_sub_lords: Dict[int, SubLord],
        planet_sub_lords: Dict[str, SubLord],
        house_lords: Optional[Dict[int, str]] = None,
    ) -> Dict[str, List[int]]:
        """Apply KP's four significator levels (A: star occupant, B: occupant,
        C: star of owner, D: house owner). Sub-lord is not substituted for
        the star-lord hierarchy.
        """
        house_lords = house_lords or {}
        if any(not 1 <= int(house) <= 12 for house in planet_houses.values()):
            raise ValueError("All KP planet houses must be in 1..12")
        if any(not 1 <= int(house) <= 12 for house in house_lords):
            raise ValueError("All KP house-lord keys must be in 1..12")
        significators = {planet: set() for planet in planet_houses}
        for planet, occupied_house in planet_houses.items():
            if planet not in planet_sub_lords:
                continue
            star_lord = planet_sub_lords[planet].vimshottari_lord
            # A: houses occupied by the planet's star lord.
            if star_lord in planet_houses:
                significators[planet].add(planet_houses[star_lord])
            # B: house occupied by the planet itself.
            significators[planet].add(occupied_house)
            # C: houses owned by the planet's star lord.
            for house, owner in house_lords.items():
                if owner == star_lord:
                    significators[planet].add(int(house))
            # D: houses owned by the planet itself.
            for house, owner in house_lords.items():
                if owner == planet:
                    significators[planet].add(int(house))
        return {planet: sorted(houses) for planet, houses in significators.items()}

    # ================================================================
    # 6. MASTER METHOD
    # ================================================================
    @classmethod
    def calculate_all(cls, planet_longitudes: Dict[str, float],
                      planet_houses: Dict[str, int],
                      ascendant_lon: float = 0.0,
                      cusp_longitudes: Optional[Dict[int, float]] = None,
                      query_datetime: Optional[datetime] = None,
                      day_of_week: int = 0,
                      year: int = 2026,
                      jd_ut: float | None = None,
                      kp_ayanamsa: float | None = None,
                      house_lords: Optional[Dict[int, str]] = None) -> KPResult:
        """Calculate complete KP system analysis."""
        # Sub-lords for all planets
        planet_sub_lords = {}
        for p_name, p_lon in planet_longitudes.items():
            planet_sub_lords[p_name] = cls.get_sub_lord(p_lon)

        # Cuspal sub-lords (if cusp longitudes provided)
        # Equal-house guesses are not KP Placidus cusps. Missing cusps are
        # represented as unavailable, never silently fabricated.
        cuspal_sub_lords = (
            cls.calculate_cuspal_sub_lords(cusp_longitudes)
            if cusp_longitudes is not None else {}
        )

        # Ruling planets
        ruling_planets = cls.calculate_ruling_planets(
            planet_longitudes, ascendant_lon, query_datetime, day_of_week
        )

        # Significators
        significators = cls.calculate_significators(
            planet_houses, cuspal_sub_lords, planet_sub_lords, house_lords
        )

        return KPResult(
            planet_sub_lords=planet_sub_lords,
            cuspal_sub_lords=cuspal_sub_lords,
            ruling_planets=ruling_planets,
            kp_ayanamsa=(kp_ayanamsa if kp_ayanamsa is not None
                         else cls.get_kp_ayanamsa(jd_ut) if jd_ut is not None else None),
            significators=significators,
        )


if __name__ == "__main__":
    kp = KPSystem()

    test_lons = {"Sun": 45.5, "Moon": 120.0, "Mars": 200.0, "Mercury": 65.0,
                 "Jupiter": 300.0, "Venus": 15.0, "Saturn": 250.0}
    test_houses = {"Sun": 5, "Moon": 1, "Mars": 9, "Mercury": 4,
                   "Jupiter": 11, "Venus": 6, "Saturn": 2}

    result = kp.calculate_all(test_lons, test_houses, ascendant_lon=100.0)

    print("=" * 60)
    print("KP SYSTEM — COMPLETE ANALYSIS")
    print("=" * 60)

    print(f"\nKP Ayanamsa (2026): {result.kp_ayanamsa:.2f}°")

    print("\nRULING PLANETS:")
    for k, v in result.ruling_planets.items():
        print(f"  {k}: {v}")

    print("\nPLANET SUB-LORDS:")
    for p, s in result.planet_sub_lords.items():
        print(f"  {p}: {s.nakshatra} (Pada {s.pada}) → Star Lord: {s.vimshottari_lord} → Sub Lord: {s.sub_lord}")

    print("\nCUSPAL SUB-LORDS:")
    for h, s in list(result.cuspal_sub_lords.items())[:4]:
        print(f"  House {h}: {s.nakshatra} → Sub Lord: {s.sub_lord}")

    print("\nSIGNIFICATORS:")
    for p, sigs in result.significators.items():
        print(f"  {p}: houses {sigs}")
