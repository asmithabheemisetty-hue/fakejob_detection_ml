
import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

# Get backend directory
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR.parent / ".env")


def resolve_database_url(
    database_url: str | None = None,
    app_env: str | None = None,
) -> str:
    configured_url = database_url or os.getenv("DATABASE_URL")
    environment = (app_env or os.getenv("APP_ENV", "local")).lower()
    if not configured_url:
        if environment == "production":
            raise RuntimeError(
                "DATABASE_URL must be set to PostgreSQL in production; "
                "the local SQLite database is not persistent on hosted services"
            )
        return f"sqlite:///{BASE_DIR / 'fake_jobs.db'}"

    if configured_url.startswith("postgres://"):
        configured_url = f"postgresql://{configured_url[len('postgres://'):]}"

    url = make_url(configured_url)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    elif url.drivername.startswith("sqlite"):
        if environment == "production":
            raise RuntimeError(
                "Production requires PostgreSQL; SQLite files on hosted services "
                "are ephemeral"
            )
    else:
        raise ValueError("DATABASE_URL must use PostgreSQL or SQLite")
    return url.render_as_string(hide_password=False)


DATABASE_URL = resolve_database_url()
DATABASE_URL_OBJECT = make_url(DATABASE_URL)
CONNECT_ARGS = (
    {"check_same_thread": False}
    if DATABASE_URL_OBJECT.get_backend_name() == "sqlite"
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=CONNECT_ARGS,
    pool_pre_ping=True,
)

# Create database session
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for database models
Base = declarative_base()


# Database dependency for FastAPI
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def initialize_database():
    Base.metadata.create_all(bind=engine)
    columns = {column["name"] for column in inspect(engine).get_columns("jobs")}

    migrations = {
        "submitted_by_user_id": "INTEGER REFERENCES users(id)",
        "company_profile": "TEXT",
        "requirements": "TEXT",
        "company_website": "VARCHAR(500)",
        "company_domain": "VARCHAR(253)",
        "status": "VARCHAR(20) NOT NULL DEFAULT 'pending'",
        "review_note": "TEXT",
        "reviewed_at": "DATETIME",
        "employer_verification_status": "VARCHAR(20) NOT NULL DEFAULT 'pending'",
        "employer_verification_note": "TEXT",
        "employer_verified_at": "DATETIME",
        "employer_verified_by_admin_id": "INTEGER REFERENCES admins(id)",
    }

    with engine.begin() as connection:
        for column, definition in migrations.items():
            if column not in columns:
                connection.execute(
                    text(f"ALTER TABLE jobs ADD COLUMN {column} {definition}")
                )
                if column == "status":
                    connection.execute(
                        text(
                            "UPDATE jobs SET status = CASE "
                            "WHEN is_approved = 1 THEN 'approved' "
                            "ELSE 'pending' END"
                        )
                    )
        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_jobs_status ON jobs(status)")
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS "
                "ix_jobs_submitted_by_user_id ON jobs(submitted_by_user_id)"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS "
                "ix_jobs_employer_verification_status "
                "ON jobs(employer_verification_status)"
            )
        )
        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_jobs_company_domain ON jobs(company_domain)")
        )
