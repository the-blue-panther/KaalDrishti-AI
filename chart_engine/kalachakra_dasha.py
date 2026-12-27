"""
Kalachakra Dasha (कालचक्र दशा) - Wheel of Time
================================================

Complex nakshatra-based dasha system with 85+ year cycle.
Each nakshatra pada maps to a specific sign and dasha lord.

Reference: Brihat Parashara Hora Shastra, Chapters 48-54
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from chart_engine.angle_utils import normalize_deg, partition_index


# Classical Kalachakra tables: four nakshatra groups, each with four
# pada-specific 9-sign dasha sequences.
KALACHAKRA_GROUPS = {
    "Savya-I": {"Ashwini", "Krittika", "Punarvasu", "Ashlesha", "Hasta", "Swati", "Mula", "Uttara Ashadha", "Purva Bhadrapada", "Revati"},
    "Savya-II": {"Bharani", "Pushya", "Chitra", "Purva Ashadha", "Uttara Bhadrapada"},
    "Apasavya-I": {"Rohini", "Magha", "Vishakha", "Shravana"},
    "Apasavya-II": {"Mrigashira", "Ardra", "Purva Phalguni", "Uttara Phalguni", "Anuradha", "Jyeshtha", "Dhanishtha", "Shatabhisha"},
}

KALACHAKRA_SEQUENCES = {
    "Savya-I": [
        ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius"],
        ["Capricorn", "Aquarius", "Pisces", "Scorpio", "Libra", "Virgo", "Cancer", "Leo", "Gemini"],
        ["Taurus", "Aries", "Pisces", "Aquarius", "Capricorn", "Sagittarius", "Aries", "Taurus", "Gemini"],
        ["Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"],
    ],
    "Savya-II": [
        ["Scorpio", "Libra", "Virgo", "Cancer", "Leo", "Gemini", "Taurus", "Aries", "Pisces"],
        ["Aquarius", "Capricorn", "Sagittarius", "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo"],
        ["Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces", "Scorpio", "Libra", "Virgo"],
        ["Cancer", "Leo", "Gemini", "Taurus", "Aries", "Pisces", "Aquarius", "Capricorn", "Sagittarius"],
    ],
    "Apasavya-I": [
        ["Sagittarius", "Capricorn", "Aquarius", "Pisces", "Aries", "Taurus", "Gemini", "Leo", "Cancer"],
        ["Virgo", "Libra", "Scorpio", "Pisces", "Aquarius", "Capricorn", "Sagittarius", "Scorpio", "Libra"],
        ["Virgo", "Leo", "Cancer", "Gemini", "Taurus", "Aries", "Sagittarius", "Capricorn", "Aquarius"],
        ["Pisces", "Aries", "Taurus", "Gemini", "Leo", "Cancer", "Virgo", "Libra", "Scorpio"],
    ],
    "Apasavya-II": [
        ["Pisces", "Aquarius", "Capricorn", "Sagittarius", "Scorpio", "Libra", "Virgo", "Leo", "Cancer"],
        ["Gemini", "Taurus", "Aries", "Sagittarius", "Capricorn", "Aquarius", "Pisces", "Aries", "Taurus"],
        ["Gemini", "Leo", "Cancer", "Virgo", "Libra", "Scorpio", "Pisces", "Aquarius", "Capricorn"],
        ["Sagittarius", "Scorpio", "Libra", "Virgo", "Leo", "Cancer", "Gemini", "Taurus", "Aries"],
    ],
}

KALACHAKRA_PARAMAYUSH = {
    "Savya-I": [100, 85, 83, 86],
    "Savya-II": [100, 85, 83, 86],
    "Apasavya-I": [86, 83, 85, 100],
    "Apasavya-II": [86, 83, 85, 100],
}

KALACHAKRA_SIGN_YEARS = {
    "Aries": 7, "Taurus": 16, "Gemini": 9, "Cancer": 21,
    "Leo": 5, "Virgo": 9, "Libra": 16, "Scorpio": 7,
    "Sagittarius": 10, "Capricorn": 4, "Aquarius": 4, "Pisces": 10,
}

KALACHAKRA_LORDS = {
    "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury",
    "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury",
    "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter",
    "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
}


@dataclass
class KalachakraPeriod:
    nakshatra_index: int
    pada: int
    sign: str
    lord: str
    duration_years: float
    start_date: str
    end_date: str

    def to_dict(self) -> dict:
        return {"nakshatra": self.nakshatra_index, "pada": self.pada,
                "sign": self.sign, "lord": self.lord,
                "duration_years": self.duration_years,
                "start": self.start_date, "end": self.end_date}


class KalachakraDasha:

    @classmethod
    def calculate(cls, moon_lon: float, birth: datetime) -> List[KalachakraPeriod]:
        """Continue sequentially through subsequent padas for up to 120 years."""
        moon_lon = normalize_deg(moon_lon)
        current = (birth.replace(tzinfo=timezone.utc)
                   if birth.tzinfo is None or birth.utcoffset() is None
                   else birth.astimezone(timezone.utc))
        absolute_pada = partition_index(moon_lon, 360.0, 108, wrap=True)
        initial_fraction = (moon_lon * 108.0 / 360.0) - absolute_pada
        nakshatras = [
            "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
            "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
            "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha",
            "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
            "Shravana", "Dhanishtha", "Shatabhisha", "Purva Bhadrapada",
            "Uttara Bhadrapada", "Revati",
        ]
        periods: List[KalachakraPeriod] = []
        cumulative_years = 0.0
        for offset in range(108):
            pada_index = (absolute_pada + offset) % 108
            nak_idx, pada_zero = divmod(pada_index, 4)
            pada_number = pada_zero + 1
            nak_name = nakshatras[nak_idx]
            group = next(name for name, members in KALACHAKRA_GROUPS.items()
                         if nak_name in members)
            sequence = KALACHAKRA_SEQUENCES[group][pada_zero]
            paramayush = KALACHAKRA_PARAMAYUSH[group][pada_zero]
            elapsed = initial_fraction * paramayush if offset == 0 else 0.0
            within_sequence = 0.0
            for sign in sequence:
                nominal = float(KALACHAKRA_SIGN_YEARS[sign])
                next_cumulative = within_sequence + nominal
                consumed = max(0.0, elapsed - within_sequence)
                remaining = max(0.0, nominal - consumed)
                if remaining > 1e-12:
                    end_date = current + timedelta(days=remaining * 365.2425)
                    periods.append(KalachakraPeriod(
                        nak_idx, pada_number, sign, KALACHAKRA_LORDS[sign],
                        remaining, current.isoformat(), end_date.isoformat()
                    ))
                    current = end_date
                    cumulative_years += remaining
                within_sequence = next_cumulative
                if cumulative_years >= 120.0:
                    return periods
        return periods

    @classmethod
    def get_current(cls, periods: List[KalachakraPeriod],
                    target: datetime) -> Optional[KalachakraPeriod]:
        target_utc = (target.replace(tzinfo=timezone.utc)
                      if target.tzinfo is None or target.utcoffset() is None
                      else target.astimezone(timezone.utc))
        for p in periods:
            s = datetime.fromisoformat(p.start_date) if "T" in p.start_date else datetime.strptime(p.start_date, "%d-%b, %Y").replace(tzinfo=timezone.utc)
            e = datetime.fromisoformat(p.end_date) if "T" in p.end_date else datetime.strptime(p.end_date, "%d-%b, %Y").replace(tzinfo=timezone.utc)
            if s <= target_utc < e:
                return p
        return None


if __name__ == "__main__":
    periods = KalachakraDasha.calculate(120.0, datetime(1990, 12, 1, 10, 30))
    print("KALACHAKRA DASHA")
    print("=" * 50)
    for p in periods[:10]:
        print(f"  {p.sign} ({p.lord}): {p.duration_years}yr | {p.start_date} → {p.end_date}")
