from __future__ import annotations

import pandas as pd

from auto_quote_ai.analyzer import analyze_dataframe, extract_dimensions


def test_extract_dimensions():
    assert extract_dimensions("800x400") == (800.0, 400.0)
    assert extract_dimensions("1200×600") == (1200.0, 600.0)
    assert extract_dimensions("no size") is None


def test_analyze_dataframe_learns_formula():
    df = pd.DataFrame(
        {
            "产品名称": ["A", "B", "C", "D", "E", "F"],
            "长度": [100, 200, 300, 400, 500, 600],
            "宽度": [50, 60, 70, 80, 90, 100],
            "材料成本": [20, 30, 40, 50, 60, 70],
            "数量": [1, 2, 3, 4, 5, 6],
            "历史单价": [55, 75, 95, 115, 135, 155],
        }
    )

    result = analyze_dataframe(df)

    assert result.mapping.product_name == "产品名称"
    assert result.mapping.target_price == "历史单价"
    assert result.formula.rows_used == 6
    assert result.quote_lines[0].predicted_unit_price is not None
    assert result.formula.confidence > 0.5

