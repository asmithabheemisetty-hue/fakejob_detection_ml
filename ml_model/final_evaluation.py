
import pandas as pd
import joblib

from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score
)

# 1. Paths
BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
BACKEND_DIR = PROJECT_DIR / "backend"

# 2. Load dataset
df = pd.read_csv(BASE_DIR / "fake_job_postings.csv")

columns = [
    "title",
    "company_profile",
    "description",
    "requirements"
]

df[columns] = df[columns].fillna("")
df["text"] = df[columns].agg(" ".join, axis=1)

X = df["text"]
y = df["fraudulent"]

# 3. Recreate the same data split
X_train_val, X_test, y_train_val, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# 4. Fit vectorizer on training + validation data
vectorizer = TfidfVectorizer(
    max_features=5000,
    stop_words="english"
)

X_train_vec = vectorizer.fit_transform(X_train_val)
X_test_vec = vectorizer.transform(X_test)

# 5. Train selected model
model = RandomForestClassifier(
    n_estimators=100,
    class_weight="balanced",
    random_state=42,
    n_jobs=-1
)

model.fit(X_train_vec, y_train_val)

# 6. Predict probabilities
probabilities = model.predict_proba(X_test_vec)[:, 1]

# Selected validation threshold
THRESHOLD = 0.30

predictions = (probabilities >= THRESHOLD).astype(int)

# 7. Final evaluation
print("\nFINAL TEST RESULTS")
print("Threshold:", THRESHOLD)

print("\nAccuracy:")
print(accuracy_score(y_test, predictions))

print("\nClassification Report:")
print(classification_report(
    y_test,
    predictions,
    target_names=["Genuine", "Fraudulent"],
    zero_division=0
))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, predictions))

# 8. Save final selected model
joblib.dump(vectorizer, BACKEND_DIR / "vectorizer.pkl")
joblib.dump(model, BACKEND_DIR / "job_classifier.pkl")

print("\nFinal model and vectorizer saved successfully!")
