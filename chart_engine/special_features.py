"""
Special Features — Priority 8
==============================
Implements advanced Vedic astrology features:
1. Sade Sati Analysis (Saturn transit over Moon — 7.5 year period)
2. Mangal Dosha / Kuja Dosha (Mars affliction)
3. Pitra Dosha (Ancestral affliction — Sun+Saturn+Rahu+Ketu)
4. Kundali Milan / Ashta Koota Guna Milan (Horoscope matching — 36 points)
5. Upagrahas (Dhooma, Vyatipata, Parivesha, Indrachapa, Upaketu, Gulika/Mandi, Kala)
6. Special Lagnas (Hora, Ghatika, Bhava, Varnada, Shree, Indu)
7. Planetary Avasthas (Baladi 5 states + Jagradadi 3 states)
8. Retrograde Scoring (Vakragati effects)
9. Nakshatra Details (Deity, Guna, Gana, Gender, Caste, Yoni, Nadi)
10. Tithi Classification (Nanda, Bhadra, Jaya, Rikta, Purna)

References: BPHS Chapters 7, 47, 80-83; Jataka Parijata
"""

from typing import Dict, List, Optional, Tuple, Set
from chart_engine.angle_utils import normalize_deg
from dataclasses import dataclass, field
from datetime import datetime, timedelta


# ============================================================
# NAKSHATRA DETAILS TABLE
# ============================================================
NAKSHATRA_DETAILS = [
    {"name": "Ashwini", "deity": "Ashwini Kumaras", "guna": "Tamas", "gana": "Deva", "gender": "M", "caste": "Vaishya", "yoni": "Horse", "nadi": "Adi"},
    {"name": "Bharani", "deity": "Yama", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Mleccha", "yoni": "Elephant", "nadi": "Madhya"},
    {"name": "Krittika", "deity": "Agni", "guna": "Rajas", "gana": "Rakshasa", "gender": "F", "caste": "Brahmin", "yoni": "Sheep", "nadi": "Antya"},
    {"name": "Rohini", "deity": "Brahma", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Shudra", "yoni": "Serpent", "nadi": "Antya"},
    {"name": "Mrigashira", "deity": "Soma", "guna": "Tamas", "gana": "Deva", "gender": "N", "caste": "Farmer", "yoni": "Deer", "nadi": "Madhya"},
    {"name": "Ardra", "deity": "Rudra", "guna": "Tamas", "gana": "Manushya", "gender": "F", "caste": "Butcher", "yoni": "Dog", "nadi": "Adi"},
    {"name": "Punarvasu", "deity": "Aditi", "guna": "Sattva", "gana": "Deva", "gender": "M", "caste": "Vaishya", "yoni": "Cat", "nadi": "Adi"},
    {"name": "Pushya", "deity": "Brihaspati", "guna": "Tamas", "gana": "Deva", "gender": "M", "caste": "Kshatriya", "yoni": "Ram", "nadi": "Madhya"},
    {"name": "Ashlesha", "deity": "Naga", "guna": "Sattva", "gana": "Rakshasa", "gender": "F", "caste": "Mleccha", "yoni": "Cat", "nadi": "Antya"},
    {"name": "Magha", "deity": "Pitrs", "guna": "Tamas", "gana": "Rakshasa", "gender": "F", "caste": "Shudra", "yoni": "Rat", "nadi": "Antya"},
    {"name": "Purva Phalguni", "deity": "Bhaga", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Brahmin", "yoni": "Rat", "nadi": "Madhya"},
    {"name": "Uttara Phalguni", "deity": "Aryaman", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Kshatriya", "yoni": "Cow", "nadi": "Adi"},
    {"name": "Hasta", "deity": "Savitr", "guna": "Rajas", "gana": "Deva", "gender": "M", "caste": "Vaishya", "yoni": "Buffalo", "nadi": "Adi"},
    {"name": "Chitra", "deity": "Tvashtr", "guna": "Tamas", "gana": "Rakshasa", "gender": "F", "caste": "Farmer", "yoni": "Tiger", "nadi": "Madhya"},
    {"name": "Swati", "deity": "Vayu", "guna": "Tamas", "gana": "Deva", "gender": "F", "caste": "Butcher", "yoni": "Buffalo", "nadi": "Antya"},
    {"name": "Vishakha", "deity": "Indra-Agni", "guna": "Sattva", "gana": "Rakshasa", "gender": "F", "caste": "Mleccha", "yoni": "Tiger", "nadi": "Antya"},
    {"name": "Anuradha", "deity": "Mitra", "guna": "Tamas", "gana": "Deva", "gender": "M", "caste": "Shudra", "yoni": "Deer", "nadi": "Madhya"},
    {"name": "Jyeshtha", "deity": "Indra", "guna": "Sattva", "gana": "Rakshasa", "gender": "F", "caste": "Farmer", "yoni": "Deer", "nadi": "Adi"},
    {"name": "Mula", "deity": "Nirrti", "guna": "Tamas", "gana": "Rakshasa", "gender": "N", "caste": "Butcher", "yoni": "Dog", "nadi": "Adi"},
    {"name": "Purva Ashadha", "deity": "Apas", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Brahmin", "yoni": "Monkey", "nadi": "Madhya"},
    {"name": "Uttara Ashadha", "deity": "Vishvedevas", "guna": "Rajas", "gana": "Manushya", "gender": "F", "caste": "Kshatriya", "yoni": "Mongoose", "nadi": "Antya"},
    {"name": "Shravana", "deity": "Vishnu", "guna": "Rajas", "gana": "Deva", "gender": "M", "caste": "Mleccha", "yoni": "Monkey", "nadi": "Antya"},
    {"name": "Dhanishta", "deity": "Vasus", "guna": "Tamas", "gana": "Rakshasa", "gender": "F", "caste": "Farmer", "yoni": "Lion", "nadi": "Madhya"},
    {"name": "Shatabhisha", "deity": "Varuna", "guna": "Tamas", "gana": "Rakshasa", "gender": "N", "caste": "Butcher", "yoni": "Horse", "nadi": "Adi"},
    {"name": "Purva Bhadrapada", "deity": "Aja Ekapad", "guna": "Sattva", "gana": "Manushya", "gender": "M", "caste": "Brahmin", "yoni": "Lion", "nadi": "Adi"},
    {"name": "Uttara Bhadrapada", "deity": "Ahir Budhnya", "guna": "Sattva", "gana": "Manushya", "gender": "M", "caste": "Kshatriya", "yoni": "Cow", "nadi": "Madhya"},
    {"name": "Revati", "deity": "Pushan", "guna": "Sattva", "gana": "Deva", "gender": "F", "caste": "Shudra", "yoni": "Elephant", "nadi": "Antya"},
]

# ============================================================
# TITHI CLASSIFICATION
# ============================================================
TITHI_CLASSES = ["Nanda", "Bhadra", "Jaya", "Rikta", "Purna"] * 6  # 30 tithis

# ============================================================
# PLANETARY AVASTHAS — Baladi (5 age states)
# ============================================================
AVASTHA_DEGREE_RANGES = [
    (0, 6, "Bala (Child)"), (6, 12, "Kumara (Youth)"),
    (12, 18, "Yuva (Adult)"), (18, 24, "Vriddha (Old)"), (24, 30, "Mrita (Dead)")
]

AVASTHA_JAGRADADI = [
    (0, 10, "Jagrat (Awake)"), (10, 20, "Swapna (Dream)"), (20, 30, "Sushupti (Sleep)")
]


@dataclass
class SpecialFeaturesResult:
    sade_sati: Dict
    mangal_dosha: Dict
    pitra_dosha: Dict
    upagrahas: Dict[str, Optional[float]]
    special_lagnas: Dict[str, int]
    avasthas: Dict[str, Dict[str, str]]
    retrograde_scoring: Dict[str, float]
    nakshatra_details: Dict[str, Dict]
    tithi_classification: str

    def to_dict(self) -> dict:
        return {
            "sade_sati": self.sade_sati,
            "mangal_dosha": self.mangal_dosha,
            "pitra_dosha": self.pitra_dosha,
            "upagrahas": self.upagrahas,
            "special_lagnas": self.special_lagnas,
            "avasthas": self.avasthas,
            "retrograde_scoring": self.retrograde_scoring,
            "nakshatra_details": self.nakshatra_details,
            "tithi_classification": self.tithi_classification,
        }


class SpecialFeaturesEngine:
    """Master engine for all Priority 8 special features."""

    # ================================================================
    # 1. SADE SATI (Saturn transit over Moon — 7.5 year period)
    # ================================================================
    @staticmethod
    def analyze_sade_sati(moon_sign_idx: int, saturn_transit_sign_idx: int) -> Dict:
        """Analyze Sade Sati status."""
        diff = (saturn_transit_sign_idx - moon_sign_idx) % 12

        if diff == 0:
            phase = "Peak Sade Sati (Saturn over Moon)"
            intensity = 1.0
        elif diff == 11:
            phase = "Rising Sade Sati (First Phase)"
            intensity = 0.5
        elif diff == 1:
            phase = "Setting Sade Sati (Third Phase)"
            intensity = 0.7
        else:
            phase = "No Sade Sati"
            intensity = 0.0

        return {"in_sade_sati": intensity > 0, "phase": phase, "intensity": intensity,
                "moon_sign_idx": moon_sign_idx, "saturn_transit_idx": saturn_transit_sign_idx}

    # ================================================================
    # 2. MANGAL DOSHA / KUJA DOSHA
    # ================================================================
    @staticmethod
    def detect_mangal_dosha(planet_houses: Dict[str, int], asc_sign_idx: int = 0) -> Dict:
        """Detect Mangal Dosha from Lagna, Moon, and Venus."""
        mars_house = planet_houses.get("Mars", 0)
        dosha_houses = {1, 2, 4, 7, 8, 12}
        from_lagna = mars_house in dosha_houses

        moon_house = planet_houses.get("Moon")
        from_moon = False
        if mars_house and moon_house:
            mars_from_moon = ((mars_house - moon_house) % 12) + 1
            from_moon = mars_from_moon in dosha_houses

        venus_house = planet_houses.get("Venus")
        from_venus = False
        if mars_house and venus_house:
            mars_from_venus = ((mars_house - venus_house) % 12) + 1
            from_venus = mars_from_venus in dosha_houses

        severity = "None"
        if from_lagna and from_moon and from_venus:
            severity = "Severe (Triple Mangal Dosha)"
        elif from_lagna and from_moon:
            severity = "Strong"
        elif from_lagna:
            severity = "Moderate"
        elif from_moon or from_venus:
            severity = "Mild"

        return {"has_mangal_dosha": severity != "None", "severity": severity,
                "from_lagna": from_lagna, "from_moon": from_moon, "from_venus": from_venus,
                "mars_house": mars_house, "dosha_houses": list(dosha_houses)}

    # ================================================================
    # 3. PITRA DOSHA
    # ================================================================
    @staticmethod
    def detect_pitra_dosha(planet_houses: Dict[str, int], planet_signs: Optional[Dict[str, int]] = None) -> Dict:
        """Detect Pitra Dosha (ancestral affliction)."""
        indicators = []
        if "Sun" in planet_houses and "Rahu" in planet_houses and planet_houses["Sun"] == planet_houses.get("Rahu", -1):
            indicators.append("Sun-Rahu conjunction")
        if "Sun" in planet_houses and "Saturn" in planet_houses and planet_houses["Sun"] == planet_houses.get("Saturn", -1):
            indicators.append("Sun-Saturn conjunction")
        if "Saturn" in planet_houses and "Rahu" in planet_houses and planet_houses["Saturn"] == planet_houses.get("Rahu", -1):
            indicators.append("Saturn-Rahu conjunction")
        # Dusthana placement alone is insufficient to diagnose Pitra Dosha;
        # require an explicit Sun/Saturn/Rahu conjunction or affliction.

        return {"has_pitra_dosha": len(indicators) > 0, "indicators": indicators,
                "severity": "Severe" if len(indicators) >= 3 else ("Moderate" if len(indicators) >= 2 else ("Mild" if len(indicators) == 1 else "None"))}

    # ================================================================
    # 4. UPAGRAHAS (7 sub-planets)
    # ================================================================
    @staticmethod
    def calculate_upagrahas(sun_lon: float) -> Dict[str, Optional[float]]:
        """Calculate the solar-longitude Upagrahas.

        Gulika and Kala require weekday-specific sunrise/sunset subdivisions.
        They are reported unavailable here rather than as fabricated offsets.
        ""
        sun_lon = normalize_deg(sun_lon)
        dhooma = normalize_deg(sun_lon + 133.33333333333334)
        vyatipata = normalize_deg(360.0 - dhooma)
        parivesha = normalize_deg(vyatipata + 180.0)
        indrachapa = normalize_deg(360.0 - parivesha)
        upaketu = normalize_deg(sun_lon + 330.0)
        gulika = None
        kala = None

        return {"Dhooma": round(dhooma, 2), "Vyatipata": round(vyatipata, 2),
                "Parivesha": round(parivesha, 2), "Indrachapa": round(indrachapa, 2),
                "Upaketu": round(upaketu, 2), "Gulika": round(gulika, 2), "Kala": round(kala, 2)}

    # ================================================================
    # 5. SPECIAL LAGNAS
    # ================================================================
    @staticmethod
    def calculate_special_lagnas(
        sun_lon: float, moon_lon: float, asc_lon: float,
        birth_time_hours: float, sunrise_hours: float,
    ) -> Dict[str, int]:
        """Calculate time-based lagnas from the sunrise-anchored solar longitude."""
        sun_lon = normalize_deg(sun_lon)
        moon_lon = normalize_deg(moon_lon)
        asc_lon = normalize_deg(asc_lon)
        elapsed_hours = (birth_time_hours - sunrise_hours) % 24.0

        hora_lon = normalize_deg(sun_lon + elapsed_hours * 30.0)
        bhava_lon = normalize_deg(sun_lon + elapsed_hours * 15.0)
        ghati_lon = normalize_deg(sun_lon + elapsed_hours * 75.0)

        nakshatra_span = 360.0 / 27.0
        moon_nakshatra_fraction = (moon_lon % nakshatra_span) / nakshatra_span
        shree_lon = normalize_deg(asc_lon + moon_nakshatra_fraction * 360.0)

        sign_lords = [
            "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
            "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
        ]
        moon_sign_idx = int(moon_lon // 30.0)
        asc_sign_idx = int(asc_lon // 30.0)
        ninth_lord_moon = sign_lords[(moon_sign_idx + 8) % 12]
        ninth_lord_asc = sign_lords[(asc_sign_idx + 8) % 12]
        kala_rays = {
            "Sun": 30, "Moon": 16, "Mars": 6, "Mercury": 8,
            "Jupiter": 10, "Venus": 12, "Saturn": 1,
        }
        ray_sum = kala_rays[ninth_lord_moon] + kala_rays[ninth_lord_asc]
        indu_count = ray_sum % 12 or 12
        indu_sign_idx = (moon_sign_idx + indu_count - 1) % 12

        hora_sign_idx = int(hora_lon // 30.0)
        asc_count = (asc_sign_idx + 1) if asc_sign_idx % 2 == 0 else (12 - asc_sign_idx)
        hora_count = (hora_sign_idx + 1) if hora_sign_idx % 2 == 0 else (12 - hora_sign_idx)
        varnada_count = ((asc_count + hora_count - 1) % 12) + 1
        varnada_sign_idx = (asc_sign_idx + varnada_count - 1) % 12

        return {
            "Hora Lagna": int(hora_lon // 30.0) + 1,
            "Bhava Lagna": int(bhava_lon // 30.0) + 1,
            "Ghatika Lagna": int(ghati_lon // 30.0) + 1,
            "Shree Lagna": int(shree_lon // 30.0) + 1,
            "Indu Lagna": indu_sign_idx + 1,
            "Varnada Lagna": varnada_sign_idx + 1,
        }

    # 6. PLANETARY AVASTHAS
    # ================================================================
    @staticmethod
    def calculate_avasthas(planet_longitudes: Dict[str, float]) -> Dict[str, Dict[str, str]]:
        """Calculate Baladi by sign parity and Jagradadi by planetary dignity."""
        sign_lords = [
            "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
            "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
        ]
        exaltation = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5,
                      "Jupiter": 3, "Venus": 11, "Saturn": 6}
        debilitation = {"Sun": 6, "Moon": 7, "Mars": 3, "Mercury": 11,
                        "Jupiter": 9, "Venus": 5, "Saturn": 0}
        own_signs = {"Sun": {4}, "Moon": {3}, "Mars": {0, 7},
                     "Mercury": {2, 5}, "Jupiter": {8, 11},
                     "Venus": {1, 6}, "Saturn": {9, 10}}
        friends = {
            "Sun": {"Moon", "Mars", "Jupiter"}, "Moon": {"Sun", "Mercury"},
            "Mars": {"Sun", "Moon", "Jupiter"}, "Mercury": {"Sun", "Venus"},
            "Jupiter": {"Sun", "Moon", "Mars"}, "Venus": {"Mercury", "Saturn"},
            "Saturn": {"Mercury", "Venus"},
        }
        enemies = {
            "Sun": {"Venus", "Saturn"}, "Moon": set(), "Mars": {"Mercury"},
            "Mercury": {"Moon"}, "Jupiter": {"Mercury", "Venus"},
            "Venus": {"Sun", "Moon"}, "Saturn": {"Sun", "Moon", "Mars"},
        }

        avasthas = {}
        for planet, raw_lon in planet_longitudes.items():
            lon = normalize_deg(raw_lon)
            sign_idx = int(lon // 30.0)
            degree = lon % 30.0
            ranges = (AVASTHA_DEGREE_RANGES if sign_idx % 2 == 0
                      else list(reversed(AVASTHA_DEGREE_RANGES)))
            baladi = next(
                (name for low, high, name in ranges if low <= degree < high),
                "Unknown",
            )
            if planet not in sign_lords:
                sign_lord = sign_lords[sign_idx]
                if sign_idx == exaltation.get(planet, -1) or sign_idx in own_signs.get(planet, set()):
                    jagradadi = "Jagrat (Awake)"
                elif sign_idx == debilitation.get(planet, -1) or sign_lord in enemies.get(planet, set()):
                    jagradadi = "Sushupti (Sleep)"
                elif sign_lord in friends.get(planet, set()):
                    jagradadi = "Swapna (Dream)"
                else:
                    jagradadi = "Swapna (Dream)"
            else:
                jagradadi = "Unknown"
            avasthas[planet] = {"baladi": baladi, "jagradadi": jagradadi}
        return avasthas

    # 7. RETROGRADE SCORING
    # ================================================================
    @staticmethod
    def score_retrograde(retrograde_status: Dict[str, bool]) -> Dict[str, float]:
        """Score retrograde planets — retrograde increases chesta bala."""
        scoring = {}
        retro_strength = {"Mercury": 1.3, "Venus": 1.25, "Mars": 1.15,
                          "Jupiter": 1.2, "Saturn": 1.1, "Sun": 1.0, "Moon": 1.0}
        for p_name, is_retro in retrograde_status.items():
            if is_retro:
                scoring[p_name] = retro_strength.get(p_name, 1.15)
            else:
                scoring[p_name] = 1.0
        return scoring

    # ================================================================
    # 8. NAKSHATRA DETAILS
    # ================================================================
    @staticmethod
    def get_nakshatra_details(nakshatra_indices: Dict[str, int]) -> Dict[str, Dict]:
        """Get detailed nakshatra information for planets."""
        details = {}
        for p_name, nak_idx in nakshatra_indices.items():
            if 0 <= nak_idx < 27:
                details[p_name] = NAKSHATRA_DETAILS[nak_idx]
            else:
                details[p_name] = {}
        return details

    # ================================================================
    # 9. TITHI CLASSIFICATION
    # ================================================================
    @staticmethod
    def classify_tithi(tithi_index: int) -> str:
        """Classify tithi as Nanda, Bhadra, Jaya, Rikta, or Purna."""
        if 0 <= tithi_index < 30:
            return TITHI_CLASSES[tithi_index]
        return "Unknown"

    # ================================================================
    # 10. MASTER METHOD
    # ================================================================
    @classmethod
    def calculate_all(cls, planet_houses: Dict[str, int],
                      planet_longitudes: Dict[str, float],
                      moon_lon: float, sun_lon: float, asc_lon: float,
                      retrograde_status: Optional[Dict[str, bool]] = None,
                      nakshatra_indices: Optional[Dict[str, int]] = None,
                      tithi_index: int = 0,
                      birth_time_hours: float = 12.0,
                      sunrise_hours: float = 6.0,
                      saturn_transit_sign: int = 0,
                      planet_signs: Optional[Dict[str, int]] = None) -> SpecialFeaturesResult:
        """Calculate all Priority 8 special features."""
        if retrograde_status is None:
            retrograde_status = {}
        if nakshatra_indices is None:
            nakshatra_indices = {
                p: int(normalize_deg(lon) * 27.0 / 360.0)
                for p, lon in planet_longitudes.items()
            }

        moon_sign_idx = int(normalize_deg(moon_lon) // 30)

        # 1. Sade Sati
        sade_sati = cls.analyze_sade_sati(moon_sign_idx, saturn_transit_sign)

        # 2. Mangal Dosha
        mangal_dosha = cls.detect_mangal_dosha(planet_houses)

        # 3. Pitra Dosha
        pitra_dosha = cls.detect_pitra_dosha(planet_houses, planet_signs)

        # 4. Upagrahas
        upagrahas = cls.calculate_upagrahas(sun_lon)

        # 5. Special Lagnas
        special_lagnas = cls.calculate_special_lagnas(sun_lon, moon_lon, asc_lon,
                                                        birth_time_hours, sunrise_hours)

        # 6. Avasthas
        avasthas = cls.calculate_avasthas(planet_longitudes)

        # 7. Retrograde Scoring
        retrograde_scoring = cls.score_retrograde(retrograde_status)

        # 8. Nakshatra Details
        nakshatra_details = cls.get_nakshatra_details(nakshatra_indices)

        # 9. Tithi Classification
        tithi_class = cls.classify_tithi(tithi_index)

        return SpecialFeaturesResult(
            sade_sati=sade_sati, mangal_dosha=mangal_dosha, pitra_dosha=pitra_dosha,
            upagrahas=upagrahas, special_lagnas=special_lagnas, avasthas=avasthas,
            retrograde_scoring=retrograde_scoring, nakshatra_details=nakshatra_details,
            tithi_classification=tithi_class,
        )


if __name__ == "__main__":
    engine = SpecialFeaturesEngine()
    test_houses = {"Sun": 5, "Moon": 1, "Mars": 2, "Mercury": 4,
                   "Jupiter": 11, "Venus": 6, "Saturn": 2, "Rahu": 10, "Ketu": 4}
    test_lons = {"Sun": 45.5, "Moon": 120.0, "Mars": 50.0, "Mercury": 65.0,
                 "Jupiter": 300.0, "Venus": 15.0, "Saturn": 55.0}

    result = engine.calculate_all(test_houses, test_lons, 120.0, 45.5, 100.0,
                                   saturn_transit_sign=2, tithi_index=5)
    print("=" * 60)
    print("SPECIAL FEATURES — PRIORITY 8")
    print("=" * 60)
    print(f"\nSade Sati: {result.sade_sati}")
    print(f"\nMangal Dosha: {result.mangal_dosha}")
    print(f"\nPitra Dosha: {result.pitra_dosha}")
    print(f"\nUpagrahas: {list(result.upagrahas.keys())}")
    print(f"\nSpecial Lagnas: {result.special_lagnas}")
    print(f"\nAvasthas: {result.avasthas}")
    print(f"\nTithi Classification: {result.tithi_classification}")
