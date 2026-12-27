import swisseph as swe
from chart_engine.core_config import EPHEMERIS_LOCK, swiss_ephemeris_session
from chart_engine.angle_utils import normalize_deg
from chart_engine.models import PlanetName, RawAstronomicalState

_EPHEMERIS_LOCK = EPHEMERIS_LOCK

# PySwissEph constant mapping
PLANET_MAP = {
    PlanetName.SUN: swe.SUN,
    PlanetName.MOON: swe.MOON,
    PlanetName.MARS: swe.MARS,
    PlanetName.MERCURY: swe.MERCURY,
    PlanetName.JUPITER: swe.JUPITER,
    PlanetName.VENUS: swe.VENUS,
    PlanetName.SATURN: swe.SATURN,
    PlanetName.RAHU: swe.MEAN_NODE, # Mean Node is classically heavily used for Vedic
}

class AstronomyCore:
    @staticmethod
    def calculate_raw_state(jd_ut: float, node_mode: str = "mean") -> dict[PlanetName, RawAstronomicalState]:
        """
        Executes the computationally heavy swe.calc_ut for all classical planets ONCE.
        Calculations use Sidereal geometry guaranteed by core_config.py.
        """
        # Swiss Ephemeris keeps sidereal mode in process-global state. Set it
        # at the calculation boundary, not only during module import, because
        # another library in the same Python process may have changed it.
        if node_mode not in {"mean", "true"}:
            raise ValueError("node_mode must be 'mean' or 'true'")
        planet_map = dict(PLANET_MAP)
        planet_map[PlanetName.RAHU] = swe.TRUE_NODE if node_mode == "true" else swe.MEAN_NODE
        with swiss_ephemeris_session(swe.SIDM_LAHIRI):
            raw_state_cache = {}

            for name, swe_id in planet_map.items():
                # FLG_SWIEPH may fall back to Moshier where data files are unavailable.
                flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
                result, ret_flag = swe.calc_ut(jd_ut, swe_id, flags)
                if ret_flag < 0:
                    raise RuntimeError(f"Swiss Ephemeris failed for {name.value}: flag={ret_flag}")
                lon, lat, _dist, speed_lon, _speed_lat, _speed_dist = result
                raw_state_cache[name] = RawAstronomicalState(
                    planet_id=swe_id,
                    name=name,
                    longitude_ecliptic=normalize_deg(lon),
                    latitude=lat,
                    speed=speed_lon,
                    ephemeris_flags=ret_flag,
                )

        # Ketu is geometrically the exact diametric opposite of Rahu (180 degrees)
        rahu_lon = raw_state_cache[PlanetName.RAHU].longitude_ecliptic
        ketu_lon = normalize_deg(rahu_lon + 180.0)

        raw_state_cache[PlanetName.KETU] = RawAstronomicalState(
            planet_id=-1,
            name=PlanetName.KETU,
            longitude_ecliptic=ketu_lon,
            latitude=0.0,
            speed=raw_state_cache[PlanetName.RAHU].speed,
            ephemeris_flags=raw_state_cache[PlanetName.RAHU].ephemeris_flags,
        )

        return raw_state_cache

    @staticmethod
    def calculate_one_raw_state(
        jd_ut: float, name: PlanetName, node_mode: str = "mean"
    ) -> RawAstronomicalState:
        """Calculate one Lahiri sidereal position with a selectable node model."""
        if name not in PLANET_MAP and name != PlanetName.KETU:
            raise ValueError(f"unsupported ephemeris body: {name}")
        if node_mode not in {"mean", "true"}:
            raise ValueError("node_mode must be 'mean' or 'true'")
        node_id = swe.TRUE_NODE if node_mode == "true" else swe.MEAN_NODE
        swe_id = node_id if name in {PlanetName.RAHU, PlanetName.KETU} else PLANET_MAP[name]
        flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
        with swiss_ephemeris_session(swe.SIDM_LAHIRI):
            result, ret_flag = swe.calc_ut(jd_ut, swe_id, flags)
        if ret_flag < 0:
            raise RuntimeError(f"Swiss Ephemeris failed for {name.value}: flag={ret_flag}")
        lon, lat, _dist, speed_lon, _speed_lat, _speed_dist = result
        lon = normalize_deg(lon)
        if name == PlanetName.KETU:
            lon = normalize_deg(lon + 180.0)
            lat = 0.0
        return RawAstronomicalState(
            planet_id=-1 if name == PlanetName.KETU else swe_id,
            name=name,
            longitude_ecliptic=lon,
            latitude=lat,
            speed=speed_lon,
            ephemeris_flags=ret_flag,
        )
