from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
SHARED_SRC = ROOT / "packages" / "shared"
if str(SHARED_SRC) not in sys.path:
    sys.path.append(str(SHARED_SRC))

from database import Base, engine, ensure_database_exists, get_db  # noqa: E402
from models_db import UserCredential, UserProfileRow  # noqa: E402
from matrimonial_shared import (  # noqa: E402
    ActivityEvent,
    InterestRequest,
    MatchResult,
    MembershipPlan,
    UserProfile,
    rank_candidates,
)
from security import create_access_token, hash_password, verify_password, decode_access_token  # noqa: E402

app = FastAPI(title="Matrimonial API", version="0.1.0")
bearer_scheme = HTTPBearer(auto_error=False)


class SignupRequest(BaseModel):
    email: Optional[str] = None
    mobile_number: Optional[str] = None
    password: str = Field(min_length=6)
    signup_method: str
    profile_manager: str


class SignupResponse(BaseModel):
    account_id: str
    verification_required: bool = True


class LoginRequest(BaseModel):
    email: Optional[str] = None
    mobile_number: Optional[str] = None
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OTPVerifyRequest(BaseModel):
    account_id: str
    otp: str = Field(min_length=4, max_length=8)


class SubscriptionRequest(BaseModel):
    profile_id: str
    plan_name: str


class ChatMessage(BaseModel):
    from_profile_id: str
    text: str
    translated_text: Optional[str] = None
    sent_at: datetime = Field(default_factory=datetime.utcnow)


class ReportRequest(BaseModel):
    reporter_profile_id: str
    reported_profile_id: str
    reason: str
    details: Optional[str] = None


class BlockRequest(BaseModel):
    blocker_profile_id: str
    blocked_profile_id: str


class SuccessStory(BaseModel):
    story_id: str
    couple_names: str
    summary: str
    wedding_date: Optional[str] = None
    city: Optional[str] = None


class AdminProfileReview(BaseModel):
    profile_id: str
    approved: bool
    notes: Optional[str] = None


interests: List[InterestRequest] = []
chat_threads: dict[str, List[ChatMessage]] = {}
activity_feed: List[ActivityEvent] = []
reports: List[ReportRequest] = []
blocks: List[BlockRequest] = []
profile_reviews: List[AdminProfileReview] = []
success_stories: List[SuccessStory] = [
    SuccessStory(
        story_id="story_001",
        couple_names="Aarav & Diya",
        summary="Matched over shared values and family priorities; now happily married.",
        wedding_date="2025-12-11",
        city="Pune",
    )
]


@app.on_event("startup")
def startup() -> None:
    ensure_database_exists()
    Base.metadata.create_all(bind=engine)


def _profile_row_to_model(row: UserProfileRow) -> UserProfile:
    data = json.loads(row.profile_json)
    return UserProfile.model_validate(data)


def _get_user_by_identifier(db: Session, email: Optional[str], mobile_number: Optional[str]):
    if email:
        user = (
            db.query(UserCredential)
            .filter(UserCredential.email == email.strip().lower())
            .first()
        )
        if user:
            return user
    if mobile_number:
        user = (
            db.query(UserCredential)
            .filter(UserCredential.mobile_number == mobile_number.strip())
            .first()
        )
        if user:
            return user
    return None


def _auth_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token",
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserCredential:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise _auth_error()

    subject = decode_access_token(credentials.credentials)
    if not subject:
        raise _auth_error()

    user = db.query(UserCredential).filter(UserCredential.account_id == subject).first()
    if not user:
        raise _auth_error()
    return user

membership_plans = [
    MembershipPlan(
        name="Free",
        monthly_price_inr=0,
        benefits=["Limited interests", "Browse profiles", "Basic filters"],
    ),
    MembershipPlan(
        name="Gold",
        monthly_price_inr=1499,
        benefits=["Unlimited interests", "Direct chat", "View profile viewers"],
    ),
    MembershipPlan(
        name="Platinum",
        monthly_price_inr=2999,
        benefits=[
            "Everything in Gold",
            "Contact reveal after consent",
            "Priority listing",
            "Advanced filters",
        ],
    ),
    MembershipPlan(
        name="Elite",
        monthly_price_inr=5999,
        benefits=[
            "Everything in Platinum",
            "Relationship manager",
            "Assisted matchmaking",
            "Featured profile boosts",
        ],
    ),
]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "matrimonial-api"}


@app.post("/auth/signup", response_model=SignupResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> SignupResponse:
    if not payload.email and not payload.mobile_number:
        raise HTTPException(status_code=400, detail="Email or mobile number is required")

    existing = _get_user_by_identifier(db, payload.email, payload.mobile_number)
    if existing:
        raise HTTPException(status_code=409, detail="User already exists")

    account_id = f"acct_{uuid4().hex[:12]}"
    user = UserCredential(
        account_id=account_id,
        email=payload.email.strip().lower() if payload.email else None,
        mobile_number=payload.mobile_number.strip() if payload.mobile_number else None,
        password_hash=hash_password(payload.password),
        signup_method=payload.signup_method,
        profile_manager=payload.profile_manager,
        verified=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")
    return SignupResponse(account_id=account_id)


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if not payload.email and not payload.mobile_number:
        raise HTTPException(status_code=400, detail="Email or mobile number is required")

    user = _get_user_by_identifier(db, payload.email, payload.mobile_number)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user.account_id)
    return TokenResponse(access_token=token)


@app.get("/users/me")
def users_me(current_user: UserCredential = Depends(get_current_user)) -> dict:
    return {
        "account_id": current_user.account_id,
        "email": current_user.email,
        "mobile_number": current_user.mobile_number,
        "verified": current_user.verified,
    }


@app.post("/auth/verify-otp")
def verify_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)) -> dict:
    account = (
        db.query(UserCredential).filter(UserCredential.account_id == payload.account_id).first()
    )
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    account.verified = True
    db.add(account)
    db.commit()
    return {"verified": True, "account_id": payload.account_id}


@app.post("/profiles", response_model=UserProfile)
def create_profile(
    profile: UserProfile,
    db: Session = Depends(get_db),
    current_user: UserCredential = Depends(get_current_user),
) -> UserProfile:
    if current_user.account_id != profile.account_id:
        raise HTTPException(status_code=403, detail="Cannot create profile for another account")

    if (
        db.query(UserCredential)
        .filter(UserCredential.account_id == profile.account_id)
        .first()
        is None
    ):
        raise HTTPException(status_code=400, detail="Account must be created first")

    profile.updated_at = datetime.utcnow()
    payload_json = json.dumps(profile.model_dump(mode="json"))

    row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == profile.profile_id).first()
    if not row:
        row = UserProfileRow(
            profile_id=profile.profile_id,
            account_id=profile.account_id,
            full_name=profile.basic_info.full_name,
            age=profile.basic_info.age,
            gender=profile.basic_info.gender,
            height_cm=profile.basic_info.height_cm,
            city=profile.basic_info.city,
            state=profile.basic_info.state,
            country=profile.basic_info.country,
            religion=profile.basic_info.religion,
            caste=profile.basic_info.caste,
            mother_tongue=profile.basic_info.mother_tongue,
            degree=profile.education_career.degree,
            occupation=profile.education_career.occupation,
            income_range=profile.education_career.income_range,
            diet=profile.lifestyle.diet.value if profile.lifestyle.diet else None,
            marital_status=profile.basic_info.marital_status.value,
            premium_tier=profile.premium_tier,
            profile_json=payload_json,
        )
    else:
        if row.account_id != current_user.account_id:
            raise HTTPException(status_code=403, detail="Cannot update profile you do not own")
        row.full_name = profile.basic_info.full_name
        row.age = profile.basic_info.age
        row.gender = profile.basic_info.gender
        row.height_cm = profile.basic_info.height_cm
        row.city = profile.basic_info.city
        row.state = profile.basic_info.state
        row.country = profile.basic_info.country
        row.religion = profile.basic_info.religion
        row.caste = profile.basic_info.caste
        row.mother_tongue = profile.basic_info.mother_tongue
        row.degree = profile.education_career.degree
        row.occupation = profile.education_career.occupation
        row.income_range = profile.education_career.income_range
        row.diet = profile.lifestyle.diet.value if profile.lifestyle.diet else None
        row.marital_status = profile.basic_info.marital_status.value
        row.premium_tier = profile.premium_tier
        row.profile_json = payload_json

    db.add(row)
    db.commit()
    activity_feed.append(
        ActivityEvent(profile_id=profile.profile_id, event_type="profile_created")
    )
    return profile


@app.get("/profiles/{profile_id}", response_model=UserProfile)
def get_profile(profile_id: str, db: Session = Depends(get_db)) -> UserProfile:
    row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == profile_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _profile_row_to_model(row)


@app.patch("/profiles/{profile_id}", response_model=UserProfile)
def update_profile(
    profile_id: str,
    profile: UserProfile,
    db: Session = Depends(get_db),
    current_user: UserCredential = Depends(get_current_user),
) -> UserProfile:
    row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == profile_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Profile not found")
    if row.account_id != current_user.account_id:
        raise HTTPException(status_code=403, detail="Cannot update profile you do not own")

    profile.updated_at = datetime.utcnow()
    profile.profile_id = profile_id
    profile.account_id = current_user.account_id
    profile_json = json.dumps(profile.model_dump(mode="json"))

    row.full_name = profile.basic_info.full_name
    row.age = profile.basic_info.age
    row.gender = profile.basic_info.gender
    row.height_cm = profile.basic_info.height_cm
    row.city = profile.basic_info.city
    row.state = profile.basic_info.state
    row.country = profile.basic_info.country
    row.religion = profile.basic_info.religion
    row.caste = profile.basic_info.caste
    row.mother_tongue = profile.basic_info.mother_tongue
    row.degree = profile.education_career.degree
    row.occupation = profile.education_career.occupation
    row.income_range = profile.education_career.income_range
    row.diet = profile.lifestyle.diet.value if profile.lifestyle.diet else None
    row.marital_status = profile.basic_info.marital_status.value
    row.premium_tier = profile.premium_tier
    row.profile_json = profile_json

    db.add(row)
    db.commit()
    activity_feed.append(ActivityEvent(profile_id=profile_id, event_type="profile_updated"))
    return profile


@app.get("/search", response_model=List[UserProfile])
def search_profiles(
    db: Session = Depends(get_db),
    age_min: int = Query(default=18, ge=18),
    age_max: int = Query(default=100, le=100),
    city: Optional[str] = None,
    religion: Optional[str] = None,
    caste: Optional[str] = None,
    degree: Optional[str] = None,
    profession: Optional[str] = None,
    mother_tongue: Optional[str] = None,
    diet: Optional[str] = None,
) -> List[UserProfile]:
    query = db.query(UserProfileRow).filter(UserProfileRow.age >= age_min, UserProfileRow.age <= age_max)

    if city:
        query = query.filter(UserProfileRow.city == city)
    if religion:
        query = query.filter(UserProfileRow.religion == religion)
    if caste:
        query = query.filter(UserProfileRow.caste == caste)
    if degree:
        query = query.filter(UserProfileRow.degree == degree)
    if profession:
        query = query.filter(UserProfileRow.occupation == profession)
    if mother_tongue:
        query = query.filter(UserProfileRow.mother_tongue == mother_tongue)
    if diet:
        query = query.filter(UserProfileRow.diet == diet)

    rows = query.order_by(UserProfileRow.updated_at.desc()).limit(100).all()
    return [_profile_row_to_model(row) for row in rows]


@app.get("/matches/recommended/{profile_id}", response_model=List[MatchResult])
def recommended_matches(profile_id: str, db: Session = Depends(get_db)) -> List[MatchResult]:
    seeker_row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == profile_id).first()
    if not seeker_row:
        raise HTTPException(status_code=404, detail="Seeker profile not found")

    seeker = _profile_row_to_model(seeker_row)
    candidates = [
        _profile_row_to_model(row)
        for row in db.query(UserProfileRow).filter(UserProfileRow.profile_id != profile_id).all()
    ]

    ranked = rank_candidates(seeker, candidates)
    activity_feed.append(
        ActivityEvent(profile_id=profile_id, event_type="recommendations_requested")
    )
    return ranked[:30]


@app.post("/interests")
def send_interest(payload: InterestRequest, db: Session = Depends(get_db)) -> dict:
    from_profile = db.query(UserProfileRow).filter(UserProfileRow.profile_id == payload.from_profile_id).first()
    to_profile = db.query(UserProfileRow).filter(UserProfileRow.profile_id == payload.to_profile_id).first()
    if not from_profile or not to_profile:
        raise HTTPException(status_code=404, detail="Profile(s) not found")

    interests.append(payload)
    activity_feed.append(
        ActivityEvent(
            profile_id=payload.from_profile_id,
            event_type="interest_sent",
            metadata={"to": payload.to_profile_id},
        )
    )
    return {"status": "sent"}


@app.get("/interests/{profile_id}", response_model=List[InterestRequest])
def list_interests(profile_id: str) -> List[InterestRequest]:
    return [
        item
        for item in interests
        if item.to_profile_id == profile_id or item.from_profile_id == profile_id
    ]


@app.post("/chat/{conversation_id}/messages")
def send_chat_message(conversation_id: str, message: ChatMessage, db: Session = Depends(get_db)) -> dict:
    sender = db.query(UserProfileRow).filter(UserProfileRow.profile_id == message.from_profile_id).first()
    if not sender:
        raise HTTPException(status_code=404, detail="Sender profile not found")

    chat_threads.setdefault(conversation_id, []).append(message)
    activity_feed.append(
        ActivityEvent(
            profile_id=message.from_profile_id,
            event_type="message_sent",
            metadata={"conversation_id": conversation_id},
        )
    )
    return {"status": "delivered"}


@app.get("/chat/{conversation_id}/messages", response_model=List[ChatMessage])
def list_messages(conversation_id: str) -> List[ChatMessage]:
    return chat_threads.get(conversation_id, [])


@app.post("/safety/report")
def report_user(payload: ReportRequest) -> dict:
    reports.append(payload)
    activity_feed.append(
        ActivityEvent(
            profile_id=payload.reporter_profile_id,
            event_type="report_submitted",
            metadata={"reported_profile_id": payload.reported_profile_id},
        )
    )
    return {"status": "flagged_for_review"}


@app.post("/safety/block")
def block_user(payload: BlockRequest, db: Session = Depends(get_db)) -> dict:
    blocks.append(payload)
    blocker_row = (
        db.query(UserProfileRow).filter(UserProfileRow.profile_id == payload.blocker_profile_id).first()
    )
    if blocker_row:
        blocker_profile = _profile_row_to_model(blocker_row)
        blocker_profile.hidden_from.append(payload.blocked_profile_id)
        blocker_profile.updated_at = datetime.utcnow()
        blocker_row.profile_json = json.dumps(blocker_profile.model_dump(mode="json"))
        db.add(blocker_row)
        db.commit()

    activity_feed.append(
        ActivityEvent(
            profile_id=payload.blocker_profile_id,
            event_type="user_blocked",
            metadata={"blocked_profile_id": payload.blocked_profile_id},
        )
    )
    return {"status": "blocked"}


@app.get("/subscriptions/plans", response_model=List[MembershipPlan])
def get_membership_plans() -> List[MembershipPlan]:
    return membership_plans


@app.post("/subscriptions/subscribe")
def subscribe(payload: SubscriptionRequest, db: Session = Depends(get_db)) -> dict:
    profile_row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == payload.profile_id).first()
    if not profile_row:
        raise HTTPException(status_code=404, detail="Profile not found")

    plan = next(
        (item for item in membership_plans if item.name.lower() == payload.plan_name.lower()),
        None,
    )
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    profile = _profile_row_to_model(profile_row)
    profile.premium_tier = plan.name
    profile.updated_at = datetime.utcnow()
    profile_row.premium_tier = plan.name
    profile_row.profile_json = json.dumps(profile.model_dump(mode="json"))
    db.add(profile_row)
    db.commit()
    activity_feed.append(
        ActivityEvent(
            profile_id=payload.profile_id,
            event_type="subscription_updated",
            metadata={"plan": plan.name},
        )
    )
    return {"status": "active", "plan": plan.name}


@app.get("/notifications/feed/{profile_id}", response_model=List[ActivityEvent])
def notifications_feed(profile_id: str) -> List[ActivityEvent]:
    return [event for event in activity_feed if event.profile_id == profile_id][-50:]


@app.get("/community/success-stories", response_model=List[SuccessStory])
def list_success_stories() -> List[SuccessStory]:
    return success_stories


@app.post("/community/success-stories", response_model=SuccessStory)
def add_success_story(story: SuccessStory) -> SuccessStory:
    success_stories.append(story)
    return story


@app.post("/admin/review-profile")
def review_profile(review: AdminProfileReview, db: Session = Depends(get_db)) -> dict:
    profile_row = db.query(UserProfileRow).filter(UserProfileRow.profile_id == review.profile_id).first()
    if not profile_row:
        raise HTTPException(status_code=404, detail="Profile not found")

    profile_reviews.append(review)
    if review.approved:
        profile = _profile_row_to_model(profile_row)
        profile.verification_badge.id_verified = True
        profile.updated_at = datetime.utcnow()
        profile_row.profile_json = json.dumps(profile.model_dump(mode="json"))
        db.add(profile_row)
        db.commit()

    return {"status": "review_recorded", "approved": review.approved}


@app.get("/admin/users", response_model=List[UserProfile])
def admin_users(db: Session = Depends(get_db)) -> List[UserProfile]:
    rows = db.query(UserProfileRow).order_by(UserProfileRow.updated_at.desc()).all()
    return [_profile_row_to_model(row) for row in rows]


@app.get("/admin/dashboard")
def admin_dashboard(db: Session = Depends(get_db)) -> dict:
    rows = db.query(UserProfileRow).all()
    total_profiles = len(rows)
    total_reports = len(reports)
    total_blocks = len(blocks)
    premium_users = len([row for row in rows if row.premium_tier.lower() != "free"])

    return {
        "total_profiles": total_profiles,
        "total_reports": total_reports,
        "total_blocks": total_blocks,
        "premium_users": premium_users,
        "success_stories": len(success_stories),
        "profile_reviews": len(profile_reviews),
    }
