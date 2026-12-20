
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.sql import func

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    resume_path = Column(String(255), nullable=True)
    last_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Admin(Base):
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    submitted_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    company = Column(String(200), nullable=False)
    location = Column(String(200), nullable=True)
    salary = Column(String(100), nullable=True)
    description = Column(Text, nullable=False)
    company_profile = Column(Text, nullable=True)
    requirements = Column(Text, nullable=True)
    company_website = Column(String(500), nullable=True)
    company_domain = Column(String(253), nullable=True, index=True)
    apply_link = Column(String(500), nullable=True)

    is_genuine = Column(Boolean, nullable=True)
    fraud_probability = Column(Float, nullable=True)

    is_approved = Column(Boolean, default=False, nullable=False)
    status = Column(String(20), default="pending", nullable=False, index=True)
    review_note = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    employer_verification_status = Column(
        String(20), default="pending", nullable=False, index=True
    )
    employer_verification_note = Column(Text, nullable=True)
    employer_verified_at = Column(DateTime(timezone=True), nullable=True)
    employer_verified_by_admin_id = Column(
        Integer, ForeignKey("admins.id"), nullable=True
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())
