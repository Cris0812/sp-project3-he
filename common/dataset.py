from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data" / "employee_attrition_hr_2026.csv"

def load_column(csv_path=DEFAULT_CSV, column="monthly_income"):
    return pd.read_csv(csv_path)[column].tolist()