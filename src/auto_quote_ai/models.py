from __future__ import annotations

from pydantic import BaseModel, Field


class ColumnMapping(BaseModel):
    product_name: str | None = None
    target_price: str | None = None
    quantity: str | None = None
    numeric_features: list[str] = Field(default_factory=list)
    text_features: list[str] = Field(default_factory=list)


class FormulaTerm(BaseModel):
    column: str
    coefficient: float


class FormulaModel(BaseModel):
    target_column: str | None
    intercept: float
    terms: list[FormulaTerm]
    expression: str
    confidence: float
    validation_mape: float | None = None
    rows_used: int
    warnings: list[str] = Field(default_factory=list)


class QuoteLine(BaseModel):
    row: int
    product_name: str | None = None
    predicted_unit_price: float | None = None
    quantity: float | None = None
    predicted_amount: float | None = None
    actual_price: float | None = None
    error_rate: float | None = None
    needs_review: bool
    reason: str


class AnalysisResult(BaseModel):
    row_count: int
    columns: list[str]
    mapping: ColumnMapping
    formula: FormulaModel
    quote_lines: list[QuoteLine]
    suggestions: list[str]

