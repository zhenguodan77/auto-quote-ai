from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

from .data_loader import clean_number
from .models import AnalysisResult, ColumnMapping, FormulaModel, FormulaTerm, QuoteLine


NAME_HINTS = ("产品", "名称", "品名", "型号", "item", "product", "name")
PRICE_HINTS = ("单价", "价格", "报价", "售价", "price", "unit price", "amount")
QUANTITY_HINTS = ("数量", "qty", "quantity", "件数")


def analyze_dataframe(df: pd.DataFrame) -> AnalysisResult:
    mapping = infer_columns(df)
    working = normalize_dataframe(df, mapping)
    formula = infer_formula(working, mapping)
    quote_lines = build_quote_lines(working, mapping, formula)
    suggestions = build_suggestions(mapping, formula, quote_lines)

    return AnalysisResult(
        row_count=len(df),
        columns=[str(c) for c in df.columns],
        mapping=mapping,
        formula=formula,
        quote_lines=quote_lines,
        suggestions=suggestions,
    )


def infer_columns(df: pd.DataFrame) -> ColumnMapping:
    columns = [str(c) for c in df.columns]
    lowered = {c: c.lower() for c in columns}

    product_name = first_hint_match(lowered, NAME_HINTS)
    target_price = first_hint_match(lowered, PRICE_HINTS)
    quantity = first_hint_match(lowered, QUANTITY_HINTS)

    numeric_features: list[str] = []
    text_features: list[str] = []

    for column in columns:
        numeric_ratio = df[column].map(clean_number).notna().mean() if len(df) else 0
        if numeric_ratio >= 0.55:
            if column != target_price:
                numeric_features.append(column)
        else:
            if column != product_name:
                text_features.append(column)

    if not product_name and text_features:
        product_name = text_features[0]

    return ColumnMapping(
        product_name=product_name,
        target_price=target_price,
        quantity=quantity,
        numeric_features=numeric_features,
        text_features=text_features,
    )


def first_hint_match(lowered: dict[str, str], hints: tuple[str, ...]) -> str | None:
    for column, lower in lowered.items():
        if any(hint in lower for hint in hints):
            return column
    return None


def normalize_dataframe(df: pd.DataFrame, mapping: ColumnMapping) -> pd.DataFrame:
    working = df.copy()
    for column in mapping.numeric_features:
        working[column] = working[column].map(clean_number)
    if mapping.target_price:
        working[mapping.target_price] = working[mapping.target_price].map(clean_number)
    if mapping.quantity:
        working[mapping.quantity] = working[mapping.quantity].map(clean_number)

    for column in list(working.columns):
        if column not in mapping.numeric_features:
            extracted = working[column].map(extract_dimensions)
            if extracted.notna().sum() >= 2:
                width_col = f"{column}_width"
                height_col = f"{column}_height"
                area_col = f"{column}_area_m2"
                working[width_col] = extracted.map(lambda v: v[0] if v else None)
                working[height_col] = extracted.map(lambda v: v[1] if v else None)
                working[area_col] = extracted.map(lambda v: round(v[0] * v[1] / 1_000_000, 6) if v else None)
                mapping.numeric_features.extend([width_col, height_col, area_col])

    return working


def extract_dimensions(value: object) -> tuple[float, float] | None:
    if value is None or pd.isna(value):
        return None
    text = str(value)
    match = re.search(r"(\d+(?:\.\d+)?)\s*[*xX×]\s*(\d+(?:\.\d+)?)", text)
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


def infer_formula(df: pd.DataFrame, mapping: ColumnMapping) -> FormulaModel:
    warnings: list[str] = []
    features = [c for c in mapping.numeric_features if c in df.columns]

    if not mapping.target_price:
        warnings.append("未识别到历史单价列，当前只能生成待人工校准的基础报价公式。")
        return FormulaModel(
            target_column=None,
            intercept=0,
            terms=[FormulaTerm(column=c, coefficient=1.0) for c in features[:5]],
            expression=build_expression(0, [(c, 1.0) for c in features[:5]]),
            confidence=0.2 if features else 0.0,
            rows_used=len(df),
            warnings=warnings,
        )

    usable = df[[mapping.target_price, *features]].dropna()
    usable = usable.replace([np.inf, -np.inf], np.nan).dropna()
    if len(usable) < max(4, len(features) + 1) or not features:
        warnings.append("可用于学习公式的有效行数不足，建议上传更多包含历史单价的样本。")
        avg = float(usable[mapping.target_price].mean()) if len(usable) else 0.0
        return FormulaModel(
            target_column=mapping.target_price,
            intercept=round(avg, 4),
            terms=[],
            expression=f"{avg:.2f}",
            confidence=0.25 if len(usable) else 0.0,
            rows_used=len(usable),
            warnings=warnings,
        )

    selected = select_features(usable, mapping.target_price, features)
    x = usable[selected].to_numpy(dtype=float)
    y = usable[mapping.target_price].to_numpy(dtype=float)
    x_design = np.column_stack([np.ones(len(x)), x])
    coeffs, *_ = np.linalg.lstsq(x_design, y, rcond=None)
    intercept = float(coeffs[0])
    terms = [(column, float(coef)) for column, coef in zip(selected, coeffs[1:])]
    predictions = x_design @ coeffs
    mape = mean_absolute_percentage_error(y, predictions)
    confidence = score_confidence(mape, len(usable), len(selected))

    return FormulaModel(
        target_column=mapping.target_price,
        intercept=round(intercept, 4),
        terms=[FormulaTerm(column=c, coefficient=round(v, 6)) for c, v in terms],
        expression=build_expression(intercept, terms),
        confidence=confidence,
        validation_mape=round(mape, 4) if math.isfinite(mape) else None,
        rows_used=len(usable),
        warnings=warnings,
    )


def select_features(df: pd.DataFrame, target: str, features: list[str]) -> list[str]:
    scored: list[tuple[float, str]] = []
    for column in features:
        if df[column].nunique(dropna=True) <= 1:
            continue
        corr = abs(df[[column, target]].corr(numeric_only=True).iloc[0, 1])
        scored.append((0 if pd.isna(corr) else float(corr), column))
    scored.sort(reverse=True)
    return [column for _, column in scored[:6]] or features[:1]


def mean_absolute_percentage_error(actual: np.ndarray, predicted: np.ndarray) -> float:
    mask = np.abs(actual) > 1e-9
    if not mask.any():
        return float("inf")
    return float(np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])))


def score_confidence(mape: float, rows: int, feature_count: int) -> float:
    accuracy_score = max(0.0, 1.0 - min(mape, 1.0))
    volume_score = min(1.0, rows / 50)
    simplicity_penalty = max(0.75, 1.0 - feature_count * 0.03)
    return round(accuracy_score * 0.7 + volume_score * 0.2 + simplicity_penalty * 0.1, 3)


def build_expression(intercept: float, terms: list[tuple[str, float]]) -> str:
    parts = [f"{intercept:.2f}"] if abs(intercept) > 1e-9 or not terms else []
    for column, coef in terms:
        sign = "+" if coef >= 0 else "-"
        parts.append(f"{sign} {abs(coef):.4f} * {column}")
    return " ".join(parts)


def build_quote_lines(df: pd.DataFrame, mapping: ColumnMapping, formula: FormulaModel) -> list[QuoteLine]:
    lines: list[QuoteLine] = []
    term_columns = [term.column for term in formula.terms]

    for idx, row in df.iterrows():
        missing = [column for column in term_columns if pd.isna(row.get(column))]
        predicted = None
        if not missing:
            predicted = formula.intercept + sum(row[term.column] * term.coefficient for term in formula.terms)
            predicted = max(0.0, round(float(predicted), 2))

        qty = row.get(mapping.quantity) if mapping.quantity else None
        qty_float = float(qty) if qty is not None and not pd.isna(qty) else None
        actual = row.get(mapping.target_price) if mapping.target_price else None
        actual_float = float(actual) if actual is not None and not pd.isna(actual) else None
        error_rate = None
        if predicted is not None and actual_float and actual_float > 0:
            error_rate = round(abs(predicted - actual_float) / actual_float, 4)

        needs_review = predicted is None or formula.confidence < 0.45 or (error_rate is not None and error_rate > 0.18)
        reason = "缺少公式字段: " + ", ".join(missing) if missing else "可自动报价"
        if needs_review and not missing:
            reason = "建议人工复核"

        lines.append(
            QuoteLine(
                row=int(idx) + 1,
                product_name=str(row.get(mapping.product_name)) if mapping.product_name and not pd.isna(row.get(mapping.product_name)) else None,
                predicted_unit_price=predicted,
                quantity=qty_float,
                predicted_amount=round(predicted * qty_float, 2) if predicted is not None and qty_float is not None else None,
                actual_price=actual_float,
                error_rate=error_rate,
                needs_review=needs_review,
                reason=reason,
            )
        )
    return lines


def build_suggestions(mapping: ColumnMapping, formula: FormulaModel, quote_lines: list[QuoteLine]) -> list[str]:
    suggestions = []
    if not mapping.target_price:
        suggestions.append("上传包含历史成交单价或人工报价单价的数据，系统才能反推报价公式。")
    if formula.validation_mape is not None and formula.validation_mape > 0.18:
        suggestions.append("误差偏高，建议增加材质、工艺、地区、客户等级等影响价格的字段。")
    if formula.confidence < 0.6:
        suggestions.append("当前公式适合作为初稿，正式报价前应先用 20-50 条历史订单验证。")
    review_count = sum(1 for line in quote_lines if line.needs_review)
    if review_count:
        suggestions.append(f"有 {review_count} 行被标记为需复核，可把复核后的真实价格回传作为训练样本。")
    if not suggestions:
        suggestions.append("公式稳定性较好，可以继续用新客户询价单验证并逐步沉淀行业模板。")
    return suggestions

