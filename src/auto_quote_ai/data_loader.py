from __future__ import annotations

import io
from pathlib import Path

import pandas as pd


def load_table(filename: str, content: bytes) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    buffer = io.BytesIO(content)

    if suffix in {".xlsx", ".xlsm", ".xls"}:
        df = pd.read_excel(buffer)
    elif suffix == ".csv":
        df = pd.read_csv(buffer)
    else:
        raise ValueError("Only CSV and Excel files are supported.")

    df = df.dropna(how="all").reset_index(drop=True)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def clean_number(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    text = (
        text.replace(",", "")
        .replace("￥", "")
        .replace("¥", "")
        .replace("元", "")
        .replace("mm", "")
        .replace("MM", "")
    )
    try:
        return float(text)
    except ValueError:
        return None

