
import pandas as pd
import joblib

from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# ----------------------------------
# 1. Define project paths
# ----------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
BACKEND_DIR = PROJECT_DIR / "backend"

BACKEND_DIR.mkdir(exist_ok=True)

# ----------------------------------
# 2. Load dataset
# ----------------------------------

df = pd.read_csv(BASE_DIR / "fake_job_postings.csv")

print("Dataset loaded:", df.shape)

# ----------------------------------
# 3. Handle missing text values
# ----------------------------------

text_columns = [
    "title",
    "company_profile",
    "description",
    "requirements"
]

df[text_columns] = df[text_columns].fillna("")

# ----------------------------------
# 4. Combine text columns
# ----------------------------------

df["text"] = (
    df["title"] + " " +
    df["company_profile"] + " " +
    df["description"] + " " +
    df["requirements"]
)

X = df["text"]
y = df["fraudulent"]

# ----------------------------------
# 5. Split training and testing data
# ----------------------------------

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))

# ----------------------------------
# 6. Convert text into numerical features
# ----------------------------------

vectorizer = TfidfVectorizer(
    max_features=5000,
    stop_words="english"
)

X_train_vectorized = vectorizer.fit_transform(X_train)
X_test_vectorized = vectorizer.transform(X_test)

print("\nTF-IDF training shape:", X_train_vectorized.shape)

# ----------------------------------
# 7. Train Random Forest model
# ----------------------------------

model = RandomForestClassifier(
    n_estimators=100,
    class_weight="balanced",
    random_state=42,
    n_jobs=-1
)

print("\nTraining model...")

model.fit(X_train_vectorized, y_train)

print("Model training completed!")

# ----------------------------------
# 8. Evaluate model
# ----------------------------------

y_pred = model.predict(X_test_vectorized)

print("\nAccuracy:", accuracy_score(y_test, y_pred))

print("\nClassification Report:")
print(
    classification_report(
        y_test,
        y_pred,
        target_names=["Genuine", "Fraudulent"],
        zero_division=0
    )
)

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

# ----------------------------------
# 9. Save trained model and vectorizer
# ----------------------------------

joblib.dump(vectorizer, BACKEND_DIR / "vectorizer.pkl")
joblib.dump(model, BACKEND_DIR / "job_classifier.pkl")

print("\nModel saved successfully!")
print("Saved location:", BACKEND_DIR)
