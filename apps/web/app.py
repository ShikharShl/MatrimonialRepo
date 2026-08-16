from __future__ import annotations

import os
from datetime import date
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import pandas as pd
import requests
import streamlit as st
from requests import Response
from requests.exceptions import RequestException
from requests.exceptions import SSLError


def _is_local_host(hostname: str | None) -> bool:
    return (hostname or "").lower() in {"localhost", "127.0.0.1", "::1"}


def _normalize_api_base_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return "http://localhost:8000"
    if "://" not in url:
        url = f"http://{url}"

    parsed = urlparse(url)

    # Avoid self-signed cert friction for local development endpoints.
    if parsed.scheme == "https" and _is_local_host(parsed.hostname):
        port = f":{parsed.port}" if parsed.port else ""
        path = parsed.path.rstrip("/")
        return f"http://{parsed.hostname}{port}{path}"

    return url.rstrip("/")


DEFAULT_API_BASE_URL = _normalize_api_base_url(
    os.getenv("API_BASE_URL", "http://127.0.0.1:8001")
)

if "api_base_url" not in st.session_state:
    st.session_state["api_base_url"] = DEFAULT_API_BASE_URL
if "access_token" not in st.session_state:
    st.session_state["access_token"] = ""
if "auth_account_id" not in st.session_state:
    st.session_state["auth_account_id"] = ""


def _current_api_base_url() -> str:
    return _normalize_api_base_url(st.session_state.get("api_base_url", DEFAULT_API_BASE_URL))


def _http_fallback_url(base_url: str) -> str | None:
    parsed = urlparse(base_url)
    if parsed.scheme == "https" and parsed.hostname:
        port = f":{parsed.port}" if parsed.port else ""
        path = parsed.path.rstrip("/")
        return f"http://{parsed.hostname}{port}{path}"
    return None


def _candidate_base_urls() -> list[str]:
    configured = _current_api_base_url()
    candidates: list[str] = [configured]

    http_fallback = _http_fallback_url(configured)
    if http_fallback:
        candidates.append(http_fallback)

    for local_default in [
        "http://127.0.0.1:8001",
        "http://localhost:8001",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]:
        if local_default not in candidates:
            candidates.append(local_default)

    return candidates


def _auth_headers(require_auth: bool) -> dict[str, str]:
    if not require_auth:
        return {}
    token = st.session_state.get("access_token", "").strip()
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def _request_json(
    method: str,
    path: str,
    *,
    params: dict | None = None,
    payload: dict | None = None,
    require_auth: bool = False,
) -> tuple[dict | list | None, str | None]:
    errors: list[str] = []

    for base_url in _candidate_base_urls():
        url = f"{base_url}{path}"
        try:
            response: Response = requests.request(
                method=method,
                url=url,
                params=params,
                json=payload,
                timeout=8,
                headers=_auth_headers(require_auth),
            )
            if response.status_code >= 400:
                # If the API responded, do not try unrelated fallbacks.
                try:
                    body = response.json()
                    detail = body.get("detail") if isinstance(body, dict) else body
                    return None, f"{response.status_code} {response.reason}: {detail}"
                except ValueError:
                    return None, f"{response.status_code} {response.reason}: {response.text}"
            return response.json(), None
        except SSLError as exc:
            errors.append(f"{url} -> SSL error: {exc}")
        except RequestException as exc:
            errors.append(f"{url} -> request error: {exc}")
        except ValueError as exc:
            errors.append(f"{url} -> invalid JSON response: {exc}")

    return None, " | ".join(errors)

st.set_page_config(
    page_title="SoulBridge Matrimony",
    page_icon="💍",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=Manrope:wght@400;600;700;800&display=swap');

    :root {
            --bg-1: #fff8f8;
            --bg-2: #ffe4e8;
            --ink: #2b1a1d;
            --muted: #6d4a4f;
            --accent: #d9234e;
            --accent-2: #f66a3c;
            --card: rgba(255,255,255,0.9);
            --border: rgba(217,35,78,0.16);
    }

    .stApp {
            background: radial-gradient(circle at 12% 18%, var(--bg-2), transparent 42%),
                                    radial-gradient(circle at 84% 8%, #ffe8cf, transparent 46%),
                                    linear-gradient(120deg, var(--bg-1), #fff3f5 42%, #fff9f2 100%);
      color: var(--ink);
    }

    h1, h2, h3 {
      font-family: 'DM Serif Display', serif !important;
      letter-spacing: 0.4px;
    }

    p, label, span, div, button, input, textarea {
      font-family: 'Manrope', sans-serif !important;
    }

    .hero {
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 26px;
            background: linear-gradient(145deg, var(--card), rgba(255,250,251,0.86));
      backdrop-filter: blur(6px);
            box-shadow: 0 14px 40px rgba(146, 21, 48, 0.1);
      animation: rise 500ms ease;
    }

    @keyframes rise {
      from { opacity: 0; transform: translateY(8px); }
      to { opacity: 1; transform: translateY(0); }
    }

    .metric-chip {
      border-radius: 14px;
      padding: 16px;
      border: 1px solid var(--border);
      background: rgba(255,255,255,0.62);
      box-shadow: 0 8px 22px rgba(23,33,40,0.08);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path: str, params: dict | None = None):
    return _request_json("GET", path, params=params)


def api_post(path: str, payload: dict, require_auth: bool = False):
    return _request_json("POST", path, payload=payload, require_auth=require_auth)


def show_health_banner() -> None:
    data, error = api_get("/health")
    active_base_url = _current_api_base_url()
    if error:
        st.warning("API is not reachable. Start FastAPI to enable live features.")
        st.caption(f"Configured API base URL: {active_base_url}")
    else:
        st.success(f"Connected to {data.get('service', 'API')} ({data.get('status', 'ok')})")
        st.caption(f"Configured API base URL: {active_base_url}")


def api_endpoint_controls() -> None:
    st.sidebar.subheader("API Endpoint")
    input_value = st.sidebar.text_input(
        "Base URL",
        value=st.session_state.get("api_base_url", DEFAULT_API_BASE_URL),
        help="Use your FastAPI endpoint, for example: http://127.0.0.1:8000",
    )
    st.session_state["api_base_url"] = _normalize_api_base_url(input_value)
    st.sidebar.caption(f"Using: {st.session_state['api_base_url']}")
    if st.session_state.get("access_token"):
        st.sidebar.success("Logged in")
        st.sidebar.caption(f"Account: {st.session_state.get('auth_account_id') or 'Unknown'}")
        if st.sidebar.button("Logout"):
            st.session_state["access_token"] = ""
            st.session_state["auth_account_id"] = ""
            st.sidebar.info("Logged out")
    else:
        st.sidebar.info("Not logged in")


def page_authentication() -> None:
    st.header("Create Account and Login")
    left, right = st.columns(2)

    with left:
        st.subheader("Sign Up")
        with st.form("signup_auth_form"):
            signup_email = st.text_input("Email", key="signup_email")
            signup_mobile = st.text_input("Mobile Number", key="signup_mobile")
            signup_password = st.text_input("Password", type="password", key="signup_password")
            signup_method = st.selectbox(
                "Signup Method",
                ["email", "mobile_otp", "google", "facebook", "apple"],
                key="signup_method_auth",
            )
            profile_manager = st.selectbox(
                "Profile Managed By",
                ["self", "parent", "sibling", "relative"],
                key="profile_manager_auth",
            )
            signup_btn = st.form_submit_button("Sign Up")

        if signup_btn:
            if not signup_email.strip() and not signup_mobile.strip():
                st.error("Provide Email or Mobile Number")
            elif len(signup_password.strip()) < 6:
                st.error("Password must be at least 6 characters")
            else:
                payload = {
                    "email": signup_email.strip() or None,
                    "mobile_number": signup_mobile.strip() or None,
                    "password": signup_password,
                    "signup_method": signup_method,
                    "profile_manager": profile_manager,
                }
                signup_data, signup_error = api_post("/auth/signup", payload)
                if signup_error:
                    st.error(f"Signup failed: {signup_error}")
                else:
                    st.success(
                        f"Signup successful for account {signup_data.get('account_id')}. Use Login button now."
                    )

    with right:
        st.subheader("Login")
        with st.form("login_auth_form"):
            login_email = st.text_input("Email", key="login_email")
            login_mobile = st.text_input("Mobile Number", key="login_mobile")
            login_password = st.text_input("Password", type="password", key="login_password")
            login_btn = st.form_submit_button("Login")

        if login_btn:
            payload = {
                "email": login_email.strip() or None,
                "mobile_number": login_mobile.strip() or None,
                "password": login_password,
            }
            login_data, login_error = api_post("/auth/login", payload)
            if login_error:
                st.error(f"Login failed: {login_error}")
            else:
                st.session_state["access_token"] = str(login_data.get("access_token", ""))
                me_data, me_error = _request_json("GET", "/users/me", require_auth=True)
                if me_error:
                    st.warning("Token received, but unable to load user profile")
                else:
                    st.session_state["auth_account_id"] = str(me_data.get("account_id", ""))
                st.success("Login successful")


def page_overview() -> None:
    st.markdown("<div class='hero'>", unsafe_allow_html=True)
    st.title("SoulBridge Matrimony")
    st.subheader("Modern matchmaking with trust, privacy, and community at the center")
    st.write(
        "Use the sidebar to onboard profiles, search candidates, send interests, "
        "preview recommendations, and inspect admin analytics."
    )
    st.markdown("</div>", unsafe_allow_html=True)

    dashboard, _ = api_get("/admin/dashboard")
    col1, col2, col3, col4 = st.columns(4)

    cards = [
        ("Profiles", (dashboard or {}).get("total_profiles", 0), col1),
        ("Reports", (dashboard or {}).get("total_reports", 0), col2),
        ("Premium", (dashboard or {}).get("premium_users", 0), col3),
        ("Stories", (dashboard or {}).get("success_stories", 0), col4),
    ]

    for title, value, col in cards:
        with col:
            st.markdown(
                f"<div class='metric-chip'><h3>{value}</h3><p>{title}</p></div>",
                unsafe_allow_html=True,
            )


def page_profile_creation() -> None:
    st.header("Onboarding and Profile Creation")

    if not st.session_state.get("access_token"):
        st.warning("Login first from the Authentication tab to create profile.")
        return

    with st.form("signup_form", clear_on_submit=False):
        st.subheader("Account Setup")
        col1, col2 = st.columns(2)
        with col1:
            signup_method = st.selectbox(
                "Signup Method",
                ["mobile_otp", "email", "google", "facebook", "apple"],
            )
        with col2:
            profile_manager = st.selectbox(
                "Profile Managed By", ["self", "parent", "sibling", "relative"]
            )
            profile_id = st.text_input("Profile ID", value=f"prof_{uuid4().hex[:8]}")
            account_id = st.text_input(
                "Account ID",
                value=st.session_state.get("auth_account_id", ""),
                disabled=True,
            )

        st.subheader("Basic Info")
        c1, c2, c3 = st.columns(3)
        with c1:
            full_name = st.text_input("Full Name")
            age = st.number_input("Age", min_value=18, max_value=100, value=25)
            gender = st.selectbox("Gender", ["female", "male", "non_binary"])
        with c2:
            height_cm = st.number_input("Height (cm)", min_value=120, max_value=230, value=165)
            weight_kg = st.number_input("Weight (kg)", min_value=30, max_value=200, value=60)
            marital_status = st.selectbox(
                "Marital Status", ["never_married", "divorced", "widowed"]
            )
        with c3:
            city = st.text_input("City", value="Bengaluru")
            state = st.text_input("State", value="Karnataka")
            country = st.text_input("Country", value="India")

        st.subheader("Community and Preferences")
        p1, p2, p3 = st.columns(3)
        with p1:
            religion = st.text_input("Religion")
            caste = st.text_input("Caste")
            sub_caste = st.text_input("Sub-caste")
        with p2:
            gothra = st.text_input("Gothra")
            mother_tongue = st.text_input("Mother Tongue")
            manglik_status = st.selectbox("Manglik", ["unknown", "yes", "no"])
        with p3:
            degree = st.text_input("Highest Degree")
            occupation = st.text_input("Occupation")
            income_range = st.selectbox(
                "Income Range",
                [
                    "0-5 LPA",
                    "5-10 LPA",
                    "10-20 LPA",
                    "20-35 LPA",
                    "35+ LPA",
                ],
            )

        about_me = st.text_area(
            "About Me",
            value="Grounded, family-oriented, and curious about life.",
            height=110,
        )

        pref_age = st.slider("Preferred Age Range", min_value=18, max_value=60, value=(24, 32))
        pref_city = st.text_input("Preferred Locations (comma separated)", value="Bengaluru,Pune")
        pref_edu = st.text_input("Preferred Education (comma separated)", value="B.Tech,MBA")
        pref_rel = st.text_input("Preferred Religions (comma separated)")

        submitted = st.form_submit_button("Create Profile")

    if submitted:
        generated_account_id = st.session_state.get("auth_account_id", "").strip()
        if not generated_account_id:
            st.error("Missing authenticated account. Please login again.")
            return

        profile_payload = {
            "profile_id": profile_id,
            "account_id": generated_account_id,
            "signup_method": signup_method,
            "profile_manager": profile_manager,
            "basic_info": {
                "full_name": full_name,
                "age": int(age),
                "gender": gender,
                "height_cm": int(height_cm),
                "weight_kg": int(weight_kg),
                "marital_status": marital_status,
                "body_type": None,
                "disability_status": None,
                "city": city,
                "state": state,
                "country": country,
                "religion": religion or None,
                "caste": caste or None,
                "sub_caste": sub_caste or None,
                "gothra": gothra or None,
                "mother_tongue": mother_tongue or None,
                "manglik_status": manglik_status,
            },
            "family_background": {
                "family_type": "nuclear",
                "family_values": "traditional with modern outlook",
                "father_occupation": "private service",
                "mother_occupation": "homemaker",
                "siblings_count": 1,
                "family_location": city,
            },
            "education_career": {
                "degree": degree or None,
                "institution": None,
                "occupation": occupation or None,
                "company": None,
                "income_range": income_range,
            },
            "lifestyle": {
                "diet": "veg",
                "smoking": "no",
                "drinking": "occasionally",
                "hobbies": ["travel", "reading"],
                "interests": ["music", "fitness", "family time"],
            },
            "astro_profile": {
                "date_of_birth": str(date(1998, 8, 12)),
                "time_of_birth": "08:30",
                "place_of_birth": city,
                "kundli_id": None,
                "guna_milan_score": 24,
            },
            "media": {
                "photos": [],
                "intro_video_url": None,
                "blur_photos_until_connection": True,
            },
            "about_me": about_me,
            "partner_preference": {
                "age_min": pref_age[0],
                "age_max": pref_age[1],
                "height_min_cm": 150,
                "height_max_cm": 190,
                "preferred_education": [item.strip() for item in pref_edu.split(",") if item.strip()],
                "preferred_income_ranges": [],
                "preferred_locations": [item.strip() for item in pref_city.split(",") if item.strip()],
                "preferred_religions": [item.strip() for item in pref_rel.split(",") if item.strip()],
                "preferred_castes": [],
                "preferred_mother_tongues": [],
                "preferred_diets": ["veg", "non_veg"],
                "marital_status_allowed": ["never_married", "divorced"],
                "require_horoscope_match": False,
            },
            "communication_preference": {
                "women_can_control_first_message": True,
                "reveal_contact_after_mutual_consent": True,
                "allow_voice_notes": True,
                "allow_audio_video_calls": True,
                "translation_enabled": True,
            },
            "verification_badge": {
                "id_verified": False,
                "phone_verified": False,
                "selfie_matched": False,
                "education_verified": False,
                "income_verified": False,
            },
            "premium_tier": "free",
            "incognito_mode": False,
            "hidden_from": [],
        }

        created_profile, profile_error = api_post("/profiles", profile_payload, require_auth=True)
        if profile_error:
            st.error(f"Profile creation failed: {profile_error}")
            return

        st.success("Profile created successfully")
        st.json(created_profile)


def page_search_and_matches() -> None:
    st.header("Search and Matchmaking")

    col1, col2, col3 = st.columns(3)
    with col1:
        age_min = st.number_input("Min Age", min_value=18, max_value=60, value=22)
    with col2:
        age_max = st.number_input("Max Age", min_value=18, max_value=70, value=35)
    with col3:
        city = st.text_input("City Filter", value="")

    if st.button("Search Profiles", type="primary"):
        params = {"age_min": age_min, "age_max": age_max}
        if city.strip():
            params["city"] = city.strip()

        results, error = api_get("/search", params=params)
        if error:
            st.error(error)
        else:
            if not results:
                st.info("No profiles found")
            else:
                rows = [
                    {
                        "Profile ID": item["profile_id"],
                        "Name": item["basic_info"]["full_name"],
                        "Age": item["basic_info"]["age"],
                        "City": item["basic_info"]["city"],
                        "Religion": item["basic_info"].get("religion"),
                        "Degree": item["education_career"].get("degree"),
                    }
                    for item in results
                ]
                st.dataframe(pd.DataFrame(rows), use_container_width=True)

    st.subheader("AI-style Recommendation Preview")
    seeker_profile_id = st.text_input("Seeker Profile ID")
    if st.button("Get Recommendations"):
        if not seeker_profile_id.strip():
            st.warning("Please enter a profile ID")
            return

        recs, error = api_get(f"/matches/recommended/{seeker_profile_id.strip()}")
        if error:
            st.error(error)
        else:
            if not recs:
                st.info("No recommendations yet")
            else:
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Candidate": rec["candidate_profile_id"],
                                "Match %": rec["match_percentage"],
                                "Why": ", ".join(rec["reasons"][:3]),
                            }
                            for rec in recs
                        ]
                    ),
                    use_container_width=True,
                )


def page_communication_and_safety() -> None:
    st.header("Communication and Safety")

    with st.form("interest_form"):
        st.subheader("Express Interest")
        from_profile = st.text_input("From Profile ID")
        to_profile = st.text_input("To Profile ID")
        note = st.text_input("Intro Message", value="Hi, would like to connect.")
        sent = st.form_submit_button("Send Interest")

    if sent:
        payload = {
            "from_profile_id": from_profile,
            "to_profile_id": to_profile,
            "message": note,
        }
        data, error = api_post("/interests", payload)
        if error:
            st.error(error)
        else:
            st.success(data.get("status", "sent"))

    st.subheader("Report or Block")
    col1, col2 = st.columns(2)
    with col1:
        with st.form("report_form"):
            reporter = st.text_input("Reporter Profile ID")
            reported = st.text_input("Reported Profile ID")
            reason = st.text_input("Reason", value="Suspicious behavior")
            report_now = st.form_submit_button("Report")

        if report_now:
            payload = {
                "reporter_profile_id": reporter,
                "reported_profile_id": reported,
                "reason": reason,
                "details": "Submitted from UI",
            }
            _, error = api_post("/safety/report", payload)
            if error:
                st.error(error)
            else:
                st.success("Report submitted")

    with col2:
        with st.form("block_form"):
            blocker = st.text_input("Blocker Profile ID")
            blocked = st.text_input("Blocked Profile ID")
            block_now = st.form_submit_button("Block")

        if block_now:
            payload = {"blocker_profile_id": blocker, "blocked_profile_id": blocked}
            _, error = api_post("/safety/block", payload)
            if error:
                st.error(error)
            else:
                st.success("User blocked")


def page_admin_and_membership() -> None:
    st.header("Admin, Membership, and Community")

    plans, plans_error = api_get("/subscriptions/plans")
    if plans_error:
        st.error(plans_error)
    else:
        st.subheader("Membership Plans")
        st.table(pd.DataFrame(plans))

    with st.form("subscribe_form"):
        st.subheader("Assign Premium Plan")
        pid = st.text_input("Profile ID")
        plan = st.selectbox("Plan", ["Free", "Gold", "Platinum", "Elite"])
        subscribe_btn = st.form_submit_button("Activate Plan")

    if subscribe_btn:
        payload = {"profile_id": pid, "plan_name": plan}
        result, error = api_post("/subscriptions/subscribe", payload)
        if error:
            st.error(error)
        else:
            st.success(f"Subscription updated: {result.get('plan')}")

    st.subheader("Success Stories")
    stories, stories_error = api_get("/community/success-stories")
    if stories_error:
        st.error(stories_error)
    else:
        for story in stories:
            st.info(f"{story['couple_names']} - {story['summary']}")


api_endpoint_controls()
show_health_banner()

pages = {
    "Authentication": page_authentication,
    "Overview": page_overview,
    "Onboarding": page_profile_creation,
    "Search and Matches": page_search_and_matches,
    "Communication and Safety": page_communication_and_safety,
    "Admin and Membership": page_admin_and_membership,
}

selected_page = st.sidebar.radio("Navigate", list(pages.keys()))
pages[selected_page]()
