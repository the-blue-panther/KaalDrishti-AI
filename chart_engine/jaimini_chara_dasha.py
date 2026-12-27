"""
Jaimini Chara Dasha (जैमिनी चर दशा) - Sign-based Progression
=============================================================

The most important Jaimini dasha system. Rashi-based, variable duration
calculated from the sign's position relative to its lord.

Rules (Jaimini Sutras, Chapter 1):
1. Chara dasha starts from the sign containing the Atmakaraka or Lagna
2. Duration of each sign = distance from the sign to its lord (in signs)
3. If lord is in the sign itself: 12 years
4. If lord is exalted: subtract 1 year (minimum 1)
5. If lord is debilitated: add 1 year
6. Direction: Forward for odd signs, Reverse for even signs (Savamya rule)
7. Total cycle = sum of all 12 sign durations

Reference: Jaimini Upadesha Sutras, Pada 1
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum


class ZodiacSign(str, Enum):
    ARIES = "Aries"
    TAURUS = "Taurus"
    GEMINI = "Gemini"
    CANCER = "Cancer"
    LEO = "Leo"
    VIRGO = "Virgo"
    LIBRA = "Libra"
    SCORPIO = "Scorpio"
    SAGITTARIUS = "Sagittarius"
    CAPRICORN = "Capricorn"
    AQUARIUS = "Aquarius"
    PISCES = "Pisces"

ZODIAC_ORDER = list(ZodiacSign)

SIGN_LORDS = {
    ZodiacSign.ARIES: "Mars", ZodiacSign.TAURUS: "Venus",
    ZodiacSign.GEMINI: "Mercury", ZodiacSign.CANCER: "Moon",
    ZodiacSign.LEO: "Sun", ZodiacSign.VIRGO: "Mercury",
    ZodiacSign.LIBRA: "Venus", ZodiacSign.SCORPIO: "Mars",
    ZodiacSign.SAGITTARIUS: "Jupiter", ZodiacSign.CAPRICORN: "Saturn",
    ZodiacSign.AQUARIUS: "Saturn", ZodiacSign.PISCES: "Jupiter",
}

EXALTATION = {
    "Sun": ZodiacSign.ARIES, "Moon": ZodiacSign.TAURUS,
    "Mars": ZodiacSign.CAPRICORN, "Mercury": ZodiacSign.VIRGO,
    "Jupiter": ZodiacSign.CANCER, "Venus": ZodiacSign.PISCES,
    "Saturn": ZodiacSign.LIBRA,
}

DEBILITATION = {
    "Sun": ZodiacSign.LIBRA, "Moon": ZodiacSign.SCORPIO,
    "Mars": ZodiacSign.CANCER, "Mercury": ZodiacSign.PISCES,
    "Jupiter": ZodiacSign.CAPRICORN, "Venus": ZodiacSign.VIRGO,
    "Saturn": ZodiacSign.ARIES,
}

# Odd signs = Movable/Fire/Air (forward direction)
ODD_SIGNS = {ZodiacSign.ARIES, ZodiacSign.GEMINI, ZodiacSign.LEO,
             ZodiacSign.LIBRA, ZodiacSign.SAGITTARIUS, ZodiacSign.AQUARIUS}


@dataclass
class CharaDashaPeriod:
    sign: str
    lord: str
    duration_years: float
    start_date: str
    end_date: str
    direction: str
    start_exact: str = ""
    end_exact: str = ""

    def to_dict(self) -> dict:
        return {
            "sign": self.sign, "lord": self.lord,
            "duration_years": self.duration_years,
            "start": self.start_date, "end": self.end_date,
            "direction": self.direction,
            "start_exact": self.start_exact,
            "end_exact": self.end_exact,
        }


class JaiminiCharaDasha:

    @staticmethod
    def calculate_duration(sign: ZodiacSign, lord_planet: str,
                           planet_signs: Dict[str, int], direction: str = "Forward",
                           variant: str = "SanjayRath") -> float:
        """Calculate duration in the documented Sanjay Rath or K.N. Rao variant."""
        sign_idx = ZODIAC_ORDER.index(sign)
        if lord_planet in planet_signs:
            lord_sign_idx = planet_signs[lord_planet]
        else:
            return 12.0

        if not 0 <= lord_sign_idx < 12:
            raise ValueError(f"Invalid sign index for {lord_planet}: {lord_sign_idx}")
        diff = ((lord_sign_idx - sign_idx) if direction == "Forward"
                else (sign_idx - lord_sign_idx)) % 12
        duration = float(diff) if diff > 0 else 12.0

        lord_sign = ZODIAC_ORDER[lord_sign_idx]
        if variant == "SanjayRath":
            if EXALTATION.get(lord_planet) == lord_sign:
                duration += 1.0
            if DEBILITATION.get(lord_planet) == lord_sign:
                duration = max(1.0, duration - 1.0)
        elif variant == "KN_Rao":
            duration = max(1.0, duration - 1.0)
        else:
            raise ValueError("variant must be 'SanjayRath' or 'KN_Rao'")

        return duration

    @classmethod
    def calculate_chara_dasha(cls, birth_datetime: datetime,
                              planet_signs: Dict[str, int],
                              start_sign: Optional[int] = None) -> List[CharaDashaPeriod]:
        """Build a sequential 12-sign cycle from the selected start sign.

        The engine chooses the 9th sign from Lagna as the start sign. Its
        parity fixes Savya (forward) or Apasavya (reverse) progression.
        """
        if start_sign is None:
            start_sign = 0
        if not 0 <= start_sign < 12:
            raise ValueError("start_sign must be in 0..11")
        current = (birth_datetime.replace(tzinfo=timezone.utc)
                   if birth_datetime.tzinfo is None or birth_datetime.utcoffset() is None
                   else birth_datetime.astimezone(timezone.utc))
        step = 1 if ZODIAC_ORDER[start_sign] in ODD_SIGNS else -1
        direction = "Forward" if step == 1 else "Reverse"
        periods = []
        for i in range(12):
            sign_idx = (start_sign + step * i) % 12
            sign = ZODIAC_ORDER[sign_idx]
            lord = SIGN_LORDS[sign]
            duration = cls.calculate_duration(sign, lord, planet_signs, direction)
            end_date = current + timedelta(days=duration * 365.2425)
            periods.append(CharaDashaPeriod(
                sign=sign.value, lord=lord, duration_years=duration,
                start_date=current.strftime("%d-%b, %Y"),
                end_date=end_date.strftime("%d-%b, %Y"),
                direction=direction,
                start_exact=current.isoformat(),
                end_exact=end_date.isoformat(),
            ))
            current = end_date
        return periods

    @classmethod
    def get_current_period(cls, periods: List[CharaDashaPeriod],
                           target_date: datetime) -> Optional[CharaDashaPeriod]:
        """Find the active Chara Dasha period."""
        target = (target_date.replace(tzinfo=timezone.utc)
                  if target_date.tzinfo is None or target_date.utcoffset() is None
                  else target_date.astimezone(timezone.utc))
        for p in periods:
            start = datetime.fromisoformat(p.start_exact) if p.start_exact else datetime.strptime(p.start_date, "%d-%b, %Y").replace(tzinfo=timezone.utc)
            end = datetime.fromisoformat(p.end_exact) if p.end_exact else datetime.strptime(p.end_date, "%d-%b, %Y").replace(tzinfo=timezone.utc)
            if start <= target < end:
                return p
        return None


if __name__ == "__main__":
    test_signs = {"Sun": 4, "Moon": 3, "Mars": 9, "Mercury": 5,
                  "Jupiter": 11, "Venus": 6, "Saturn": 2}
    birth = datetime(1990, 12, 1, 10, 30)

    periods = JaiminiCharaDasha.calculate_chara_dasha(birth, test_signs)
    print("=" * 60)
    print("JAIMINI CHARA DASHA")
    print("=" * 60)
    for p in periods:
        print(f"  {p.sign} ({p.lord}): {p.duration_years:.1f}yr [{p.direction}] | {p.start_date} → {p.end_date}")

    current = JaiminiCharaDasha.get_current_period(periods, datetime(2026, 7, 19))
    if current:
        print(f"\n  Current: {current.sign} until {current.end_date}")
