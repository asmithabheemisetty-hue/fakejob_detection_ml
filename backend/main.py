
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.database import get_db, initialize_database
from backend.models import Admin, Job, User
from backend.prediction import (
    FRAUD_THRESHOLD,
    ModelUnavailableError,
    predict_fraud_probability,
)
from backend.schemas import (
    AdminLogin,
    CurrentUserResponse,
    EmployerVerification,
    JobCreate,
    JobResponse,
    JobReview,
    PredictionRequest,
    PredictionResponse,
    PublicJobResponse,
    UserLogin,
    UserJobResponse,
    UserRegister,
    UserResponse,
)
from backend.security import (
    create_access_token,
    hash_password,
    verify_access_token,
    verify_password,
)

FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"

initialize_database()

app = FastAPI(
    title="Fake Job Detection Portal",
    description="API for detecting fraudulent job postings and managing verified jobs",
    version="1.0.0"
)
app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    payload = verify_access_token(credentials.credentials)
    if payload is None or payload.get("role") != "user":
        raise unauthorized

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise unauthorized

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise unauthorized
    return user


def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Admin:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or missing admin access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    payload = verify_access_token(credentials.credentials)
    if payload is None or payload.get("role") != "admin":
        raise unauthorized

    try:
        admin_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise unauthorized

    admin = db.query(Admin).filter(Admin.id == admin_id).first()
    if admin is None:
        raise unauthorized
    return admin


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    from sqlalchemy import text

    from backend.database import engine

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "healthy"}


@app.post("/user/register", response_model=UserResponse)
def register_user(user: UserRegister, db: Session = Depends(get_db)):

    # Check whether email already exists
    existing_user = db.query(User).filter(
        User.email == user.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    # Hash the password
    hashed_password = hash_password(user.password)

    # Create new user
    new_user = User(
        name=user.name,
        email=user.email,
        password_hash=hashed_password
    )

    # Save user in database
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "id": new_user.id,
        "name": new_user.name,
        "email": new_user.email,
        "message": "Registration successful"
    }


@app.post("/user/login")
def login_user(user: UserLogin, db: Session = Depends(get_db)):

    email = user.email.strip().lower()

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if not existing_user or not verify_password(
        user.password, existing_user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token(existing_user.id)

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user_id": existing_user.id,
        "name": existing_user.name
    }


@app.get("/user/me", response_model=CurrentUserResponse)
def get_user_profile(current_user: User = Depends(get_current_user)):
    return current_user


@app.post("/admin/login")
def login_admin(credentials: AdminLogin, db: Session = Depends(get_db)):
    username = credentials.username.strip().lower()
    admin = db.query(Admin).filter(Admin.username == username).first()

    if not admin or not verify_password(
        credentials.password, admin.password_hash
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    return {
        "access_token": create_access_token(admin.id, role="admin"),
        "token_type": "bearer",
        "username": admin.username,
    }


@app.get("/jobs", response_model=list[PublicJobResponse])
def list_public_jobs(
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Job).filter(
        Job.status == "approved",
        Job.is_approved.is_(True),
        Job.employer_verification_status != "rejected",
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Job.title.ilike(term))
            | (Job.company.ilike(term))
            | (Job.location.ilike(term))
            | (Job.description.ilike(term))
        )
    return (
        query.order_by(Job.created_at.desc(), Job.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@app.get("/jobs/{job_id}", response_model=PublicJobResponse)
def get_public_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(
        Job.id == job_id,
        Job.status == "approved",
        Job.is_approved.is_(True),
        Job.employer_verification_status != "rejected",
    ).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/jobs", response_model=UserJobResponse, status_code=201)
def submit_job(
    posting: JobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prediction = PredictionRequest(
        title=posting.title,
        company_profile=posting.company_profile or posting.company,
        description=posting.description,
        requirements=posting.requirements,
    )
    text = " ".join(
        (
            prediction.title,
            prediction.company_profile,
            prediction.description,
            prediction.requirements,
        )
    )
    try:
        fraud_probability = predict_fraud_probability(text)
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    job = Job(
        submitted_by_user_id=current_user.id,
        title=posting.title,
        company=posting.company,
        location=posting.location,
        salary=posting.salary,
        description=posting.description,
        company_profile=posting.company_profile,
        requirements=posting.requirements,
        company_website=str(posting.company_website),
        company_domain=(urlsplit(str(posting.company_website)).hostname or "")
        .lower()
        .removeprefix("www."),
        apply_link=str(posting.apply_link),
        is_genuine=fraud_probability < FRAUD_THRESHOLD,
        fraud_probability=fraud_probability,
        is_approved=False,
        status="pending",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@app.get("/user/jobs", response_model=list[UserJobResponse])
def list_user_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Job)
        .filter(Job.submitted_by_user_id == current_user.id)
        .order_by(Job.created_at.desc(), Job.id.desc())
        .all()
    )


@app.get("/admin/jobs", response_model=list[JobResponse])
def list_admin_jobs(
    status: Literal["pending", "approved", "rejected"] = "pending",
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return (
        db.query(Job)
        .filter(Job.status == status)
        .order_by(Job.created_at.desc(), Job.id.desc())
        .all()
    )


@app.post("/admin/jobs/{job_id}/review", response_model=JobResponse)
def review_job(
    job_id: int,
    review: JobReview,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "pending":
        raise HTTPException(status_code=409, detail="Job has already been reviewed")
    if review.status == "approved" and job.employer_verification_status == "rejected":
        raise HTTPException(
            status_code=409,
            detail="Rejected employers cannot have their jobs approved",
        )

    job.status = review.status
    job.is_approved = review.status == "approved"
    job.review_note = review.review_note
    job.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)
    return job


@app.post(
    "/admin/jobs/{job_id}/employer-verification",
    response_model=JobResponse,
)
def review_employer_verification(
    job_id: int,
    verification: EmployerVerification,
    current_admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    job.employer_verification_status = verification.status
    job.employer_verification_note = (
        verification.evidence_note.strip() if verification.evidence_note else None
    )
    job.employer_verified_at = (
        datetime.now(timezone.utc)
        if verification.status in {"verified", "rejected"}
        else None
    )
    job.employer_verified_by_admin_id = (
        current_admin.id if verification.status in {"verified", "rejected"} else None
    )
    db.commit()
    db.refresh(job)
    return job


@app.post("/predict", response_model=PredictionResponse)
def predict_job_posting(posting: PredictionRequest):
    text = " ".join(
        (
            posting.title,
            posting.company_profile,
            posting.description,
            posting.requirements,
        )
    )
    try:
        fraud_probability = predict_fraud_probability(text)
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return PredictionResponse(
        is_fraudulent=fraud_probability >= FRAUD_THRESHOLD,
        fraud_probability=fraud_probability,
        threshold=FRAUD_THRESHOLD,
    )