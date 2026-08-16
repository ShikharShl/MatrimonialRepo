from __future__ import annotations

from typing import Iterable, List, Tuple

from .models import MatchResult, UserProfile


def _has_overlap(left: List[str], right: List[str]) -> bool:
    return bool(set(item.lower() for item in left) & set(item.lower() for item in right))


def compatibility_score(seeker: UserProfile, candidate: UserProfile) -> Tuple[float, List[str]]:
    score = 0.0
    reasons: List[str] = []

    pref = seeker.partner_preference
    c_info = candidate.basic_info

    if pref.age_min <= c_info.age <= pref.age_max:
        score += 18
        reasons.append("Age preference matched")

    if (
        pref.height_min_cm is None
        or pref.height_max_cm is None
        or pref.height_min_cm <= c_info.height_cm <= pref.height_max_cm
    ):
        score += 8
        reasons.append("Height preference matched")

    if not pref.preferred_locations or c_info.city.lower() in [
        location.lower() for location in pref.preferred_locations
    ]:
        score += 12
        reasons.append("Location aligned")

    if not pref.preferred_religions or (c_info.religion and c_info.religion.lower() in [
        religion.lower() for religion in pref.preferred_religions
    ]):
        score += 10
        reasons.append("Religion preference aligned")

    if not pref.preferred_castes or (c_info.caste and c_info.caste.lower() in [
        caste.lower() for caste in pref.preferred_castes
    ]):
        score += 8
        reasons.append("Caste preference aligned")

    if not pref.preferred_education or (
        candidate.education_career.degree
        and candidate.education_career.degree.lower()
        in [edu.lower() for edu in pref.preferred_education]
    ):
        score += 12
        reasons.append("Education preference aligned")

    if not pref.preferred_income_ranges or (
        candidate.education_career.income_range
        and candidate.education_career.income_range.lower()
        in [income.lower() for income in pref.preferred_income_ranges]
    ):
        score += 10
        reasons.append("Income preference aligned")

    if not pref.preferred_mother_tongues or (
        c_info.mother_tongue
        and c_info.mother_tongue.lower()
        in [lang.lower() for lang in pref.preferred_mother_tongues]
    ):
        score += 7
        reasons.append("Mother tongue preference aligned")

    if not pref.preferred_diets or (
        candidate.lifestyle.diet and candidate.lifestyle.diet in pref.preferred_diets
    ):
        score += 5
        reasons.append("Diet preference aligned")

    if not pref.marital_status_allowed or c_info.marital_status in pref.marital_status_allowed:
        score += 5
        reasons.append("Marital status preference aligned")

    if _has_overlap(seeker.lifestyle.interests, candidate.lifestyle.interests):
        score += 3
        reasons.append("Shared interests")

    if pref.require_horoscope_match:
        guna = candidate.astro_profile.guna_milan_score
        if guna is not None and guna >= 18:
            score += 2
            reasons.append("Kundli compatibility suitable")
    else:
        score += 2

    return min(100.0, round(score, 2)), reasons


def rank_candidates(seeker: UserProfile, candidates: Iterable[UserProfile]) -> List[MatchResult]:
    results: List[MatchResult] = []
    for candidate in candidates:
        if seeker.profile_id == candidate.profile_id:
            continue
        percentage, reasons = compatibility_score(seeker, candidate)
        results.append(
            MatchResult(
                candidate_profile_id=candidate.profile_id,
                match_percentage=percentage,
                reasons=reasons,
            )
        )

    return sorted(results, key=lambda item: item.match_percentage, reverse=True)
