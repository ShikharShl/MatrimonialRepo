from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class SignupMethod(str, Enum):
    MOBILE_OTP = "mobile_otp"
    EMAIL = "email"
    GOOGLE = "google"
    FACEBOOK = "facebook"
    APPLE = "apple"


class ProfileManager(str, Enum):
    SELF = "self"
    PARENT = "parent"
    SIBLING = "sibling"
    RELATIVE = "relative"


class MaritalStatus(str, Enum):
    NEVER_MARRIED = "never_married"
    DIVORCED = "divorced"
    WIDOWED = "widowed"


class DietType(str, Enum):
    VEG = "veg"
    NON_VEG = "non_veg"
    VEGAN = "vegan"
    EGGETARIAN = "eggetarian"


class FamilyType(str, Enum):
    NUCLEAR = "nuclear"
    JOINT = "joint"


class VerificationBadge(BaseModel):
    id_verified: bool = False
    phone_verified: bool = False
    selfie_matched: bool = False
    education_verified: bool = False
    income_verified: bool = False


class BasicInfo(BaseModel):
    full_name: str
    age: int = Field(ge=18, le=100)
    gender: str
    height_cm: int = Field(ge=100, le=250)
    weight_kg: Optional[int] = Field(default=None, ge=30, le=300)
    marital_status: MaritalStatus
    body_type: Optional[str] = None
    disability_status: Optional[str] = None
    city: str
    state: str
    country: str
    religion: Optional[str] = None
    caste: Optional[str] = None
    sub_caste: Optional[str] = None
    gothra: Optional[str] = None
    mother_tongue: Optional[str] = None
    manglik_status: Optional[str] = None


class FamilyBackground(BaseModel):
    family_type: FamilyType
    family_values: Optional[str] = None
    father_occupation: Optional[str] = None
    mother_occupation: Optional[str] = None
    siblings_count: Optional[int] = Field(default=None, ge=0, le=20)
    family_location: Optional[str] = None


class EducationCareer(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    occupation: Optional[str] = None
    company: Optional[str] = None
    income_range: Optional[str] = None


class Lifestyle(BaseModel):
    diet: Optional[DietType] = None
    smoking: Optional[str] = None
    drinking: Optional[str] = None
    hobbies: List[str] = Field(default_factory=list)
    interests: List[str] = Field(default_factory=list)


class AstroProfile(BaseModel):
    date_of_birth: Optional[str] = None
    time_of_birth: Optional[str] = None
    place_of_birth: Optional[str] = None
    kundli_id: Optional[str] = None
    guna_milan_score: Optional[float] = Field(default=None, ge=0, le=36)


class ProfileMedia(BaseModel):
    photos: List[str] = Field(default_factory=list)
    intro_video_url: Optional[str] = None
    blur_photos_until_connection: bool = True


class PartnerPreference(BaseModel):
    age_min: int = Field(ge=18, le=100)
    age_max: int = Field(ge=18, le=100)
    height_min_cm: Optional[int] = Field(default=None, ge=100, le=250)
    height_max_cm: Optional[int] = Field(default=None, ge=100, le=250)
    preferred_education: List[str] = Field(default_factory=list)
    preferred_income_ranges: List[str] = Field(default_factory=list)
    preferred_locations: List[str] = Field(default_factory=list)
    preferred_religions: List[str] = Field(default_factory=list)
    preferred_castes: List[str] = Field(default_factory=list)
    preferred_mother_tongues: List[str] = Field(default_factory=list)
    preferred_diets: List[DietType] = Field(default_factory=list)
    marital_status_allowed: List[MaritalStatus] = Field(default_factory=list)
    require_horoscope_match: bool = False


class CommunicationPreference(BaseModel):
    women_can_control_first_message: bool = True
    reveal_contact_after_mutual_consent: bool = True
    allow_voice_notes: bool = True
    allow_audio_video_calls: bool = True
    translation_enabled: bool = False


class UserProfile(BaseModel):
    profile_id: str
    account_id: str
    signup_method: SignupMethod
    profile_manager: ProfileManager
    basic_info: BasicInfo
    family_background: FamilyBackground
    education_career: EducationCareer
    lifestyle: Lifestyle
    astro_profile: AstroProfile = Field(default_factory=AstroProfile)
    media: ProfileMedia = Field(default_factory=ProfileMedia)
    about_me: str = ""
    partner_preference: PartnerPreference
    communication_preference: CommunicationPreference = Field(
        default_factory=CommunicationPreference
    )
    verification_badge: VerificationBadge = Field(default_factory=VerificationBadge)
    premium_tier: str = "free"
    incognito_mode: bool = False
    hidden_from: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class InterestRequest(BaseModel):
    from_profile_id: str
    to_profile_id: str
    message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MatchResult(BaseModel):
    candidate_profile_id: str
    match_percentage: float
    reasons: List[str] = Field(default_factory=list)


class ActivityEvent(BaseModel):
    profile_id: str
    event_type: str
    metadata: dict = Field(default_factory=dict)
    at: datetime = Field(default_factory=datetime.utcnow)


class MembershipPlan(BaseModel):
    name: str
    monthly_price_inr: int
    benefits: List[str]
