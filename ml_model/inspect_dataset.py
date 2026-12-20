
import pandas as pd

# Load dataset
from pathlib import Path
import pandas as pd

# Get the directory where this Python file is located
BASE_DIR = Path(__file__).resolve().parent

# Construct CSV path
csv_path = BASE_DIR / "fake_job_postings.csv"

# Load dataset
df = pd.read_csv(csv_path)
# 1. Dataset dimensions
print("Dataset shape:", df.shape)

# 2. Column names
print("\nColumns:")
print(df.columns.tolist())

# 3. First five records
print("\nFirst five records:")
print(df.head())

# 4. Missing values
print("\nMissing values:")
print(df.isnull().sum())

# 5. Genuine vs fraudulent jobs
print("\nTarget distribution:")
print(df["fraudulent"].value_counts())

# 6. Percentage distribution
print("\nTarget percentages:")
print(df["fraudulent"].value_counts(normalize=True) * 100)
