"""Ashtottari Dasha with explicit 28-star Abhijit-adjusted longitude arcs."""
from datetime import datetime, timedelta, timezone

from chart_engine.angle_utils import normalize_deg

ASHTOTTARI_LORDS = [
    ("Sun", 6), ("Moon", 15), ("Mars", 8), ("Mercury", 17),
    ("Saturn", 10), ("Jupiter", 19), ("Rahu", 12), ("Venus", 21),
]
DAYS_IN_YEAR = 365.2425
NAKSHATRA_SPAN = 360.0 / 27.0
ABHIJIT_START = 276.0 + 40.0 / 60.0
ABHIJIT_END = 280.0 + 53.0 / 60.0 + 20.0 / 3600.0

# Contiguous lord arcs, in cyclic order. Abhijit replaces part of Uttara
# Ashadha/Shravana inside Saturn's four-star allocation, without changing
# the overall Saturn longitude span.
ASHTOTTARI_GROUP_ARCS = [
    ("Sun", 5 * NAKSHATRA_SPAN, 9 * NAKSHATRA_SPAN),
    ("Moon", 9 * NAKSHATRA_SPAN, 12 * NAKSHATRA_SPAN),
    ("Mars", 12 * NAKSHATRA_SPAN, 16 * NAKSHATRA_SPAN),
    ("Mercury", 16 * NAKSHATRA_SPAN, 19 * NAKSHATRA_SPAN),
    ("Saturn", 19 * NAKSHATRA_SPAN, 22 * NAKSHATRA_SPAN),
    ("Jupiter", 22 * NAKSHATRA_SPAN, 25 * NAKSHATRA_SPAN),
    ("Rahu", 25 * NAKSHATRA_SPAN, 2 * NAKSHATRA_SPAN),
    ("Venus", 2 * NAKSHATRA_SPAN, 5 * NAKSHATRA_SPAN),
]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class AshtottariDasha:
    @staticmethod
    def _lord_and_balance(moon_longitude_sidereal: float) -> tuple[int, float]:
        lon = normalize_deg(moon_longitude_sidereal)
        for i, (_lord, start, end) in enumerate(ASHTOTTARI_GROUP_ARCS):
            span = (end - start) % 360.0
            offset = (lon - start) % 360.0
            if offset < span:
                return i, max(0.0, min(1.0, (span - offset) / span))
        raise RuntimeError("Unable to assign longitude to an Ashtottari lord arc")

    @staticmethod
    def calculate_dashas(
        moon_longitude_sidereal: float,
        birth_datetime: datetime,
        sun_longitude: float | None = None,
        is_day_birth: bool | None = None,
        rahu_in_kendra: bool | None = None,
    ) -> list[dict]:
        """Build one 108-year cycle; balance uses the entire lord's star arc.

        Applicability follows Krishna-Paksha day / Shukla-Paksha night, with
        the optional Rahu-in-Kendra condition as an alternative.
        """
        birth = _utc(birth_datetime)
        lord_index, remaining_fraction = AshtottariDasha._lord_and_balance(
            moon_longitude_sidereal
        )
        birth_lord, lord_years = ASHTOTTARI_LORDS[lord_index]
        balance_years = remaining_fraction * lord_years

        first_end = birth + timedelta(days=balance_years * DAYS_IN_YEAR)
        first_start = first_end - timedelta(days=lord_years * DAYS_IN_YEAR)
        timeline = [{
            "system": "Ashtottari",
            "lord": birth_lord,
            "start": first_start.strftime("%d-%b, %Y"),
            "end": first_end.strftime("%d-%b, %Y"),
            "start_exact": first_start.isoformat(),
            "end_exact": first_end.isoformat(),
            "duration_years": lord_years,
            "balance_years": balance_years,
        }]

        current = first_end
        for offset in range(1, 8):
            next_index = (lord_index + offset) % 8
            lord_name, duration = ASHTOTTARI_LORDS[next_index]
            end_date = current + timedelta(days=duration * DAYS_IN_YEAR)
            timeline.append({
                "system": "Ashtottari",
                "lord": lord_name,
                "start": current.strftime("%d-%b, %Y"),
                "end": end_date.strftime("%d-%b, %Y"),
                "start_exact": current.isoformat(),
                "end_exact": end_date.isoformat(),
                "duration_years": duration,
                "balance_years": 0.0,
            })
            current = end_date

        applicable = None
        if sun_longitude is not None and is_day_birth is not None:
            elongation = normalize_deg(moon_longitude_sidereal - sun_longitude)
            shukla_paksha = elongation < 180.0
            paksha_time_rule = (not shukla_paksha and is_day_birth) or (
                shukla_paksha and not is_day_birth
            )
            applicable = bool(paksha_time_rule or rahu_in_kendra is True)
        for period in timeline:
            period["is_applicable"] = applicable
        return timeline
