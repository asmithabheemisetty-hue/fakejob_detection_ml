import logging
import pickle
from functools import lru_cache
from pathlib import Path

import joblib

MODEL_DIR = Path(__file__).resolve().parent
MODEL_PATH = MODEL_DIR / "job_classifier.pkl"
VECTORIZER_PATH = MODEL_DIR / "vectorizer.pkl"
FRAUD_THRESHOLD = 0.30

logger = logging.getLogger(__name__)


class ModelUnavailableError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_model_artifacts():
    if not MODEL_PATH.is_file() or not VECTORIZER_PATH.is_file():
        raise ModelUnavailableError(
            "The classifier and vectorizer artifacts must both be available"
        )

    try:
        vectorizer = joblib.load(VECTORIZER_PATH)
        classifier = joblib.load(MODEL_PATH)
    except (
        OSError,
        EOFError,
        pickle.UnpicklingError,
        ValueError,
        TypeError,
        ImportError,
        AttributeError,
    ) as exc:
        logger.exception("Could not load the classifier or vectorizer artifacts")
        raise ModelUnavailableError(
            "The classifier or vectorizer artifacts could not be loaded"
        ) from exc

    if not callable(getattr(classifier, "predict_proba", None)):
        raise ModelUnavailableError(
            "The classifier artifact does not support probability predictions"
        )
    if 1 not in getattr(classifier, "classes_", []):
        raise ModelUnavailableError(
            "The classifier artifact does not contain the fraudulent class"
        )

    return classifier, vectorizer


def predict_fraud_probability(text: str) -> float:
    classifier, vectorizer = load_model_artifacts()
    vectorized_text = vectorizer.transform([text])
    probabilities = classifier.predict_proba(vectorized_text)[0]
    fraud_class_index = list(classifier.classes_).index(1)
    return float(probabilities[fraud_class_index])
