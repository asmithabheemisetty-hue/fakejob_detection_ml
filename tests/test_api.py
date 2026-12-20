import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, resolve_database_url
from backend.main import app
from backend.models import Admin, Job, User
from backend.prediction import ModelUnavailableError, load_model_artifacts
from backend.security import hash_password, verify_access_token


class FakeVectorizer:
    def transform(self, texts):
        self.texts = texts
        return texts


class FakeClassifier:
    classes_ = [0, 1]

    def __init__(self, fraud_probability):
        self.fraud_probability = fraud_probability

    def predict_proba(self, texts):
        return [[1 - self.fraud_probability, self.fraud_probability]]


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.testing_session = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=cls.engine,
        )
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.testing_session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        db = self.testing_session()
        db.query(Job).delete()
        db.query(Admin).delete()
        db.query(User).delete()
        db.commit()
        self.user = User(
            name="Test User",
            email="test@example.com",
            password_hash=hash_password("correct-horse-battery"),
        )
        db.add(self.user)
        db.add(
            Admin(
                username="reviewer",
                password_hash=hash_password("reviewer-password-123"),
            )
        )
        db.commit()
        db.refresh(self.user)
        self.user_id = self.user.id
        db.close()

    def login_user(self):
        response = self.client.post(
            "/user/login",
            json={
                "email": "test@example.com",
                "password": "correct-horse-battery",
            },
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["access_token"]

    def login_admin(self):
        response = self.client.post(
            "/admin/login",
            json={"username": "reviewer", "password": "reviewer-password-123"},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["access_token"]

    def submit_job(self, token):
        return self.client.post(
            "/jobs",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": "Product Designer",
                "company": "Good Design Co",
                "location": "Remote",
                "salary": "$90,000",
                "company_profile": "A verified design studio.",
                "description": "Design accessible product experiences with our team.",
                "requirements": "Portfolio and product design experience.",
                "company_website": "https://www.gooddesign.example/about",
                "apply_link": "https://example.com/careers/designer",
            },
        )

    def test_login_returns_verifiable_jwt_and_authorizes_profile(self):
        response = self.client.post(
            "/user/login",
            json={
                "email": " TEST@example.com ",
                "password": "correct-horse-battery",
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["token_type"], "bearer")
        payload = verify_access_token(body["access_token"])
        self.assertEqual(payload["sub"], str(self.user_id))
        self.assertIn("exp", payload)

        profile = self.client.get(
            "/user/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["email"], "test@example.com")

    def test_registration_normalizes_email_and_rejects_duplicate(self):
        registration = {
            "name": "New Member",
            "email": " NEW@example.com ",
            "password": "a-secure-password",
        }
        created = self.client.post("/user/register", json=registration)
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["email"], "new@example.com")

        duplicate = self.client.post("/user/register", json=registration)
        self.assertEqual(duplicate.status_code, 409)

        login = self.client.post(
            "/user/login",
            json={"email": "new@example.com", "password": "a-secure-password"},
        )
        self.assertEqual(login.status_code, 200)

    def test_protected_profile_rejects_missing_and_invalid_tokens(self):
        self.assertEqual(self.client.get("/user/me").status_code, 401)
        response = self.client.get(
            "/user/me",
            headers={"Authorization": "Bearer not-a-valid-token"},
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_prediction_uses_training_threshold_and_combined_text(self):
        vectorizer = FakeVectorizer()
        classifier = FakeClassifier(0.30)
        with patch(
            "backend.prediction.load_model_artifacts",
            return_value=(classifier, vectorizer),
        ):
            response = self.client.post(
                "/predict",
                json={
                    "title": "Engineer",
                    "company_profile": "Example Co",
                    "description": "Build software",
                    "requirements": "Python",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "is_fraudulent": True,
                "fraud_probability": 0.30,
                "threshold": 0.30,
            },
        )
        self.assertEqual(
            vectorizer.texts,
            ["Engineer Example Co Build software Python"],
        )

    def test_prediction_rejects_empty_posting_text(self):
        response = self.client.post("/predict", json={})
        self.assertEqual(response.status_code, 422)

    def test_prediction_uses_trained_artifacts(self):
        load_model_artifacts.cache_clear()
        response = self.client.post(
            "/predict",
            json={
                "title": "Software Engineer",
                "description": "Build software and collaborate with a team.",
            },
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("is_fraudulent", body)
        self.assertGreaterEqual(body["fraud_probability"], 0.0)
        self.assertLessEqual(body["fraud_probability"], 1.0)
        self.assertEqual(body["threshold"], 0.30)

    def test_prediction_reports_missing_model_artifacts(self):
        load_model_artifacts.cache_clear()
        missing_path = Path(__file__).with_name("missing-artifact.pkl")
        with (
            patch("backend.prediction.MODEL_PATH", missing_path),
            patch("backend.prediction.VECTORIZER_PATH", missing_path),
        ):
            response = self.client.post(
                "/predict",
                json={"title": "Software Engineer"},
            )
        load_model_artifacts.cache_clear()

        self.assertEqual(response.status_code, 503)
        self.assertIn("artifacts", response.json()["detail"])

    def test_homepage_serves_the_portal(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("GoodWork", response.text)
        self.assertIn('data-page="about">About</button>', response.text)
        self.assertEqual(self.client.get("/assets/app.js").status_code, 200)
        self.assertEqual(self.client.get("/assets/styles.css").status_code, 200)

    def test_health_check_includes_database_connectivity(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})

    def test_database_url_uses_local_sqlite_by_default(self):
        self.assertTrue(
            resolve_database_url(database_url="", app_env="local").startswith(
                "sqlite:///"
            )
        )

    def test_database_url_supports_render_postgres_schemes(self):
        for source in (
            "postgres://demo:password@db.example/test",
            "postgresql://demo:password@db.example/test",
        ):
            with self.subTest(source=source):
                resolved = resolve_database_url(source, app_env="production")
                self.assertTrue(
                    resolved.startswith("postgresql+psycopg://demo:password@")
                )

    def test_database_url_builds_psycopg_engine(self):
        resolved = resolve_database_url(
            "postgresql://demo:password@db.example/test",
            app_env="production",
        )
        engine = create_engine(resolved, pool_pre_ping=True)
        try:
            self.assertEqual(engine.dialect.name, "postgresql")
            self.assertEqual(engine.dialect.driver, "psycopg")
        finally:
            engine.dispose()

    def test_production_database_configuration_fails_closed(self):
        for database_url in ("", "sqlite:///local.db"):
            with self.subTest(database_url=database_url):
                with self.assertRaises(RuntimeError):
                    resolve_database_url(database_url, app_env="production")

    def test_unknown_database_scheme_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_database_url("mysql://user:pass@host/db", app_env="local")

    def test_submission_stays_private_until_admin_approval(self):
        user_token = self.login_user()
        with patch("backend.main.predict_fraud_probability", return_value=0.65):
            submitted = self.submit_job(user_token)

        self.assertEqual(submitted.status_code, 201)
        job = submitted.json()
        self.assertEqual(job["status"], "pending")
        self.assertFalse(job["is_approved"])
        self.assertEqual(job["fraud_probability"], 0.65)
        self.assertEqual(job["company_domain"], "gooddesign.example")
        self.assertEqual(job["employer_verification_status"], "pending")

        public_jobs = self.client.get("/jobs")
        self.assertEqual(public_jobs.status_code, 200)
        self.assertEqual(public_jobs.json(), [])
        self.assertEqual(self.client.get(f"/jobs/{job['id']}").status_code, 404)

        own_jobs = self.client.get(
            "/user/jobs",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        self.assertEqual([item["id"] for item in own_jobs.json()], [job["id"]])

        admin_token = self.login_admin()
        queue = self.client.get(
            "/admin/jobs",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(queue.status_code, 200)
        self.assertEqual([item["id"] for item in queue.json()], [job["id"]])

        approved = self.client.post(
            f"/admin/jobs/{job['id']}/review",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "approved", "review_note": "Verified by the team."},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "approved")
        self.assertTrue(approved.json()["is_approved"])

        visible = self.client.get("/jobs?search=Designer")
        self.assertEqual([item["id"] for item in visible.json()], [job["id"]])
        self.assertNotIn("fraud_probability", visible.json()[0])
        self.assertNotIn("review_note", visible.json()[0])
        details = self.client.get(f"/jobs/{job['id']}")
        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.json()["apply_link"], "https://example.com/careers/designer")
        self.assertEqual(details.json()["employer_verification_status"], "pending")
        self.assertEqual(details.json()["company_domain"], "gooddesign.example")
        self.assertNotIn("employer_verification_note", details.json())

        repeated_review = self.client.post(
            f"/admin/jobs/{job['id']}/review",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "rejected"},
        )
        self.assertEqual(repeated_review.status_code, 409)

    def test_rejected_jobs_stay_private_and_users_cannot_moderate(self):
        self.assertEqual(self.client.post("/jobs", json={}).status_code, 401)
        user_token = self.login_user()
        with patch("backend.main.predict_fraud_probability", return_value=0.9):
            submitted = self.submit_job(user_token)
        self.assertEqual(submitted.status_code, 201)
        job_id = submitted.json()["id"]

        user_headers = {"Authorization": f"Bearer {user_token}"}
        self.assertEqual(self.client.get("/admin/jobs", headers=user_headers).status_code, 401)
        forbidden_review = self.client.post(
            f"/admin/jobs/{job_id}/review",
            headers=user_headers,
            json={"status": "approved"},
        )
        self.assertEqual(forbidden_review.status_code, 401)

        admin_token = self.login_admin()
        rejected = self.client.post(
            f"/admin/jobs/{job_id}/review",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "rejected", "review_note": "Could not verify employer."},
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.json()["status"], "rejected")
        self.assertEqual(self.client.get("/jobs").json(), [])
        self.assertEqual(self.client.get(f"/jobs/{job_id}").status_code, 404)

        own_jobs = self.client.get("/user/jobs", headers=user_headers)
        self.assertEqual(own_jobs.json()[0]["status"], "rejected")

    def test_job_submission_fails_without_model_and_saves_nothing(self):
        user_token = self.login_user()
        with patch(
            "backend.main.predict_fraud_probability",
            side_effect=ModelUnavailableError("model unavailable"),
        ):
            response = self.submit_job(user_token)

        self.assertEqual(response.status_code, 503)
        submissions = self.client.get(
            "/user/jobs",
            headers={"Authorization": f"Bearer {user_token}"},
        )
        self.assertEqual(submissions.json(), [])

    def test_admin_token_cannot_access_user_profile_or_post_jobs(self):
        admin_token = self.login_admin()
        headers = {"Authorization": f"Bearer {admin_token}"}
        self.assertEqual(self.client.get("/user/me", headers=headers).status_code, 401)
        self.assertEqual(self.client.get("/user/jobs", headers=headers).status_code, 401)
        self.assertEqual(self.submit_job(admin_token).status_code, 401)

    def test_admin_login_rejects_bad_credentials(self):
        response = self.client.post(
            "/admin/login",
            json={"username": "reviewer", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 401)

    def test_employer_verification_is_independent_and_rejection_hides_approved_job(self):
        user_token = self.login_user()
        with patch("backend.main.predict_fraud_probability", return_value=0.15):
            submitted = self.submit_job(user_token)
        self.assertEqual(submitted.status_code, 201)
        job_id = submitted.json()["id"]

        user_headers = {"Authorization": f"Bearer {user_token}"}
        self.assertEqual(
            self.client.post(
                f"/admin/jobs/{job_id}/employer-verification",
                headers=user_headers,
                json={
                    "status": "verified",
                    "evidence_note": "Official company site linked from its public profile.",
                },
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                f"/admin/jobs/{job_id}/employer-verification",
                json={"status": "verified", "evidence_note": "Confirmed."},
            ).status_code,
            401,
        )

        admin_token = self.login_admin()
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        missing_evidence = self.client.post(
            f"/admin/jobs/{job_id}/employer-verification",
            headers=admin_headers,
            json={"status": "verified"},
        )
        self.assertEqual(missing_evidence.status_code, 422)

        verified = self.client.post(
            f"/admin/jobs/{job_id}/employer-verification",
            headers=admin_headers,
            json={
                "status": "verified",
                "evidence_note": "Company website links to this official careers domain.",
            },
        )
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.json()["status"], "pending")
        self.assertEqual(verified.json()["employer_verification_status"], "verified")
        self.assertEqual(self.client.get("/jobs").json(), [])

        user_jobs = self.client.get("/user/jobs", headers=user_headers)
        self.assertNotIn("employer_verification_note", user_jobs.json()[0])

        approved = self.client.post(
            f"/admin/jobs/{job_id}/review",
            headers=admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approved.status_code, 200)
        public = self.client.get(f"/jobs/{job_id}")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.json()["employer_verification_status"], "verified")
        self.assertEqual(public.json()["company_domain"], "gooddesign.example")
        self.assertNotIn("fraud_probability", public.json())
        self.assertNotIn("employer_verification_note", public.json())

        rejected_employer = self.client.post(
            f"/admin/jobs/{job_id}/employer-verification",
            headers=admin_headers,
            json={
                "status": "rejected",
                "evidence_note": "The provided site is not controlled by the named company.",
            },
        )
        self.assertEqual(rejected_employer.status_code, 200)
        self.assertEqual(rejected_employer.json()["status"], "approved")
        self.assertEqual(self.client.get("/jobs").json(), [])
        self.assertEqual(self.client.get(f"/jobs/{job_id}").status_code, 404)

    def test_rejected_employer_cannot_have_pending_posting_approved(self):
        user_token = self.login_user()
        with patch("backend.main.predict_fraud_probability", return_value=0.1):
            submitted = self.submit_job(user_token)
        job_id = submitted.json()["id"]

        admin_headers = {"Authorization": f"Bearer {self.login_admin()}"}
        rejected = self.client.post(
            f"/admin/jobs/{job_id}/employer-verification",
            headers=admin_headers,
            json={
                "status": "rejected",
                "evidence_note": "Company website and application destination conflict.",
            },
        )
        self.assertEqual(rejected.status_code, 200)

        approval = self.client.post(
            f"/admin/jobs/{job_id}/review",
            headers=admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approval.status_code, 409)
        self.assertEqual(self.client.get("/jobs").json(), [])

    def test_approved_unverified_employer_is_labeled_publicly(self):
        user_token = self.login_user()
        with patch("backend.main.predict_fraud_probability", return_value=0.25):
            submitted = self.submit_job(user_token)
        job_id = submitted.json()["id"]

        admin_headers = {"Authorization": f"Bearer {self.login_admin()}"}
        approved = self.client.post(
            f"/admin/jobs/{job_id}/review",
            headers=admin_headers,
            json={"status": "approved"},
        )
        self.assertEqual(approved.status_code, 200)

        public = self.client.get(f"/jobs/{job_id}")
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.json()["employer_verification_status"], "pending")
        self.assertEqual(public.json()["company_domain"], "gooddesign.example")
        self.assertNotIn("fraud_probability", public.json())
        self.assertNotIn("employer_verification_note", public.json())

    def test_job_submission_requires_http_company_and_application_urls(self):
        token = self.login_user()
        invalid_posting = {
            "title": "Product Designer",
            "company": "Good Design Co",
            "description": "Design accessible product experiences with our team.",
            "company_website": "javascript:alert(1)",
            "apply_link": "https://example.com/apply",
        }
        response = self.client.post(
            "/jobs",
            headers={"Authorization": f"Bearer {token}"},
            json=invalid_posting,
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
