import math
from chart_engine.models import RawAstronomicalState, AstrologicalPosition, ZodiacSign, PlanetName
from chart_engine.constants import ZODIAC_ORDER
from chart_engine.angle_utils import normalize_deg, partition_index

class CoordinateTransformer:
    @staticmethod
    def transform_to_astrological(raw_states: dict[PlanetName, RawAstronomicalState]) -> dict[PlanetName, AstrologicalPosition]:
        """
        Takes the strictly frozen mathematical 0-360 degree Ecliptic array and segments it
        into the structural Zodiac blocks (Signs, Nakshatras, and Padas).
        """
        positions = {}

        for name, state in raw_states.items():
            lon = normalize_deg(state.longitude_ecliptic)

            # Integer partitioning avoids floating drift at nakshatra/pada edges.
            sign_index = partition_index(lon, 360.0, 12, wrap=True)
            sign = ZODIAC_ORDER[sign_index]
            absolute_pada = partition_index(lon, 360.0, 108, wrap=True)
            nak_index = absolute_pada // 4
            pada_index = (absolute_pada % 4) + 1

            if not math.isfinite(float(state.speed)):
                raise ValueError(f"Non-finite longitudinal speed for {name.value}")
            is_retro = state.speed < 0
            # Classical exception: Rahu and Ketu are permanently classified as Retrograde irrespective of mathematical wobble.
            if name in [PlanetName.RAHU, PlanetName.KETU]:
                is_retro = True

            positions[name] = AstrologicalPosition(
                name=name,
                longitude_ecliptic=lon,
                latitude=state.latitude,
                speed=state.speed,
                sign=sign,
                house_number=None, # Filled after the ascendant is known
                nakshatra_index=nak_index,
                nakshatra_pada=pada_index,
                is_retrograde=is_retro
            )

        return positions
