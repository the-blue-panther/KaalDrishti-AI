from pydantic import BaseModel, ConfigDict, Field
from enum import Enum

class PlanetName(str, Enum):
    SUN = "Sun"
    MOON = "Moon"
    MARS = "Mars"
    MERCURY = "Mercury"
    JUPITER = "Jupiter"
    VENUS = "Venus"
    SATURN = "Saturn"
    RAHU = "Rahu"
    KETU = "Ketu"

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

class RawAstronomicalState(BaseModel):
    """
    Represents the mathematical truth coordinates of a Planet at an exact Julian Day.
    Frozen immutability prevents any downstream system from accidentally altering core math.
    """
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    planet_id: int
    name: PlanetName
    longitude_ecliptic: float = Field(ge=0.0, lt=360.0, allow_inf_nan=False)
    latitude: float = Field(ge=-90.0, le=90.0, allow_inf_nan=False)
    speed: float = Field(allow_inf_nan=False)
    ephemeris_flags: int = 0

class AstrologicalPosition(BaseModel):
    """
    Represents the derived astrological state built from RawAstronomicalState.

    This model is immutable so downstream consumers cannot silently mutate the
    canonical positional facts after chart construction.
    """
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    name: PlanetName
    longitude_ecliptic: float = Field(ge=0.0, lt=360.0, allow_inf_nan=False)
    latitude: float = Field(ge=-90.0, le=90.0, allow_inf_nan=False)
    speed: float = Field(allow_inf_nan=False)
    sign: ZodiacSign
    house_number: int | None = Field(default=None, ge=1, le=12)
    nakshatra_index: int = Field(ge=0, le=26)
    nakshatra_pada: int = Field(ge=1, le=4)
    is_retrograde: bool
