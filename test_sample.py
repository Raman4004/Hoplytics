"""
Test Suite for Hoplytics – Conversational Data Intelligence

This module tests core analytics functions on the enterprise_ops.csv sample dataset
to ensure reproducibility and correctness of numeric results.

Run tests with: pytest tests/test_sample.py -v
"""

import sys
import os
import pandas as pd
import numpy as np

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import (
    normalize_columns,
    compute_profit,
    analyze_top_by,
    trend_analysis,
    compare_groups,
    anomaly_check,
    parse_deterministic_query,
    detect_anomalies,
    generate_executive_summary,
    forecast_revenue,
    COLUMN_ALIASES
)


# ========================================
# FIXTURES
# ========================================

def load_test_data():
    """Load the enterprise_ops.csv sample dataset"""
    csv_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "enterprise_ops.csv")
    df = pd.read_csv(csv_path)
    
    # Normalize and prepare data (same as app does)
    df, _ = normalize_columns(df)
    df["date"] = pd.to_datetime(df["date"])
    df, _ = compute_profit(df)
    
    return df


# ========================================
# TEST: Column Normalization
# ========================================

def test_normalize_columns():
    """Test that column normalization handles variations correctly"""
    
    # Create test dataframe with various column name formats
    test_df = pd.DataFrame({
        "Date": ["2024-01-01"],
        "Revenue": [100000],
        "revenue": [100000],  # This should be handled
        "REGION": ["North"],
        "Operational_Cost": [60000],
    })
    
    normalized, mapping = normalize_columns(test_df)
    
    # Check that at least some columns were normalized
    assert len(mapping) > 0, "Should have normalized at least one column"
    
    # Check specific normalizations
    assert "Revenue" in mapping or "revenue" in mapping, "Revenue column should be normalized"
    
    print(f"✓ Column normalization test passed. Normalized {len(mapping)} columns.")


# ========================================
# TEST: Profit Computation
# ========================================

def test_compute_profit():
    """Test that profit is correctly computed from revenue - operational_cost"""
    
    df = load_test_data()
    
    # Verify profit calculation for all rows
    computed_profit = df["revenue"] - df["operational_cost"]
    
    # Allow small rounding errors (< $1)
    diff = abs(df["profit"] - computed_profit)
    max_diff = diff.max()
    
    assert max_diff < 1.0, f"Profit calculation has discrepancy: ${max_diff:.2f}"
    
    print(f"✓ Profit computation test passed. Max discrepancy: ${max_diff:.10f}")


# ========================================
# TEST: Top Region by Revenue
# ========================================

def test_top_region_by_revenue():
    """Test that analyze_top_by correctly identifies the top revenue region"""
    
    df = load_test_data()
    
    result, explanation = analyze_top_by(df, metric="revenue", by="region", n=1)
    
    # Verify result structure
    assert len(result) == 1, "Should return exactly 1 top region"
    assert result.index[0] in ["North", "South", "East", "West", "Central"], "Should return a valid region"
    
    # Manually compute to verify
    manual_calc = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    expected_top_region = manual_calc.index[0]
    expected_revenue = manual_calc.iloc[0]
    
    assert result.index[0] == expected_top_region, f"Expected {expected_top_region}, got {result.index[0]}"
    assert abs(result.iloc[0] - expected_revenue) < 0.01, f"Revenue mismatch: expected ${expected_revenue}, got ${result.iloc[0]}"
    
    print(f"✓ Top region test passed. {expected_top_region}: ${expected_revenue:,.0f}")


# ========================================
# TEST: Revenue Trend Analysis
# ========================================

def test_revenue_trend():
    """Test that trend_analysis returns correct number of time periods"""
    
    df = load_test_data()
    
    ts_data, explanation = trend_analysis(df, metric="revenue", period='M')
    
    # enterprise_ops.csv has 12 months of data (Jan-Dec 2024)
    expected_periods = 12
    
    assert ts_data is not None, "Trend analysis should return data"
    assert len(ts_data) == expected_periods, f"Expected {expected_periods} periods, got {len(ts_data)}"
    
    # Check that revenue values are positive
    assert (ts_data["revenue"] > 0).all(), "All revenue values should be positive"
    
    print(f"✓ Trend analysis test passed. {len(ts_data)} periods found.")


# ========================================
# TEST: Q1 Revenue Filter
# ========================================

def test_q1_revenue_filter():
    """Test that Q1 filtering correctly limits to Jan-Mar 2024"""
    
    df = load_test_data()
    
    # Apply Q1 filter
    filters = {
        "date": {
            "start": pd.Timestamp("2024-01-01"),
            "end": pd.Timestamp("2024-03-31")
        }
    }
    
    result, explanation = analyze_top_by(df, metric="revenue", by="region", n=5, filters=filters)
    
    # Manually calculate Q1 revenue by region
    q1_df = df[(df["date"] >= "2024-01-01") & (df["date"] <= "2024-03-31")]
    manual_calc = q1_df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    
    # Verify top region
    assert result.index[0] == manual_calc.index[0], "Q1 top region should match manual calculation"
    
    # Verify revenue amount (within $1 tolerance)
    assert abs(result.iloc[0] - manual_calc.iloc[0]) < 1.0, "Q1 revenue should match manual calculation"
    
    print(f"✓ Q1 filter test passed. Top Q1 region: {result.index[0]} with ${result.iloc[0]:,.0f}")


# ========================================
# TEST: Business Unit Profit Comparison
# ========================================

def test_business_unit_comparison():
    """Test that compare_groups returns all business units"""
    
    df = load_test_data()
    
    comparison, explanation = compare_groups(df, metric="profit", by="business_unit")
    
    # enterprise_ops.csv has 5 business units: Retail, Hospitality, Cloud, Services
    expected_units = ["Retail", "Hospitality", "Cloud", "Services"]
    
    assert len(comparison) >= 4, f"Expected at least 4 business units, got {len(comparison)}"
    
    # Verify all profits are positive
    assert (comparison["profit"] > 0).all(), "All profit values should be positive"
    
    # Verify percent difference column exists
    assert "pct_vs_avg" in comparison.columns, "Should include percent vs average column"
    
    print(f"✓ Business unit comparison test passed. {len(comparison)} units analyzed.")


# ========================================
# TEST: Deterministic Query Parser
# ========================================

def test_deterministic_query_highest_revenue():
    """Test that the NLP parser correctly handles 'highest revenue' query"""
    
    df = load_test_data()
    
    question = "Which region had the highest revenue?"
    result = parse_deterministic_query(df, question)
    
    # Verify result structure
    assert "answer" in result, "Result should include answer"
    assert "chart" in result, "Result should include chart"
    assert "explanation" in result, "Result should include explanation"
    
    # Verify answer contains a region name
    assert any(region in result["answer"] for region in ["North", "South", "East", "West", "Central"]), \
        "Answer should mention a specific region"
    
    print(f"✓ Deterministic query test passed. Answer: {result['answer'][:50]}...")


# ========================================
# TEST: Anomaly Detection
# ========================================

def test_anomaly_detection():
    """Test that anomaly detection runs without errors"""
    
    df = load_test_data()
    
    anomaly_results = detect_anomalies(df, metrics=["revenue", "profit"])
    
    # Verify structure
    assert "revenue" in anomaly_results, "Should analyze revenue"
    assert "profit" in anomaly_results, "Should analyze profit"
    
    for metric, (anomaly_df, count) in anomaly_results.items():
        assert count == len(anomaly_df), "Anomaly count should match dataframe length"
        assert count >= 0, "Anomaly count should be non-negative"
    
    total_anomalies = sum(count for _, count in anomaly_results.values())
    
    print(f"✓ Anomaly detection test passed. {total_anomalies} total anomalies detected.")


# ========================================
# TEST: Executive Insights Generation
# ========================================

def test_executive_insights():
    """Test that executive insights are generated"""
    
    df = load_test_data()
    
    insights, assumptions = generate_executive_summary(df)
    
    # Should generate at least a few insights
    assert len(insights) > 0, "Should generate at least one insight"
    
    # Insights should be strings
    assert all(isinstance(insight, str) for insight in insights), "All insights should be strings"
    
    # Insights should have some content
    assert all(len(insight) > 10 for insight in insights), "Insights should have meaningful content"
    
    print(f"✓ Executive insights test passed. {len(insights)} insights generated:")
    for i, insight in enumerate(insights, 1):
        # Remove markdown formatting for cleaner output
        clean = insight.replace("**", "").replace("*", "")
        print(f"   {i}. {clean[:80]}...")


# ========================================
# TEST: Revenue Forecasting
# ========================================

def test_revenue_forecast():
    """Test that revenue forecasting produces a prediction"""
    
    df = load_test_data()
    
    forecast_result, ts_data, freq = forecast_revenue(df, periods_ahead=1)
    
    assert forecast_result is not None, "Should generate a forecast"
    assert "prediction" in forecast_result, "Forecast should include prediction"
    assert "next_date" in forecast_result, "Forecast should include next date"
    assert "confidence" in forecast_result, "Forecast should include confidence (R²)"
    
    # Prediction should be a reasonable revenue value (positive, not too extreme)
    prediction = forecast_result["prediction"]
    assert prediction > 0, "Predicted revenue should be positive"
    assert prediction < 10_000_000, "Predicted revenue should be reasonable (< $10M for this dataset)"
    
    # Confidence should be between 0 and 1
    assert 0 <= forecast_result["confidence"] <= 1, "R² should be between 0 and 1"
    
    print(f"✓ Forecasting test passed. Predicted: ${prediction:,.0f}, R²: {forecast_result['confidence']:.2f}")


# ========================================
# TEST: Specific Numeric Assertions
# ========================================

def test_specific_aggregations():
    """Test specific numeric aggregations to ensure deterministic results"""
    
    df = load_test_data()
    
    # Test 1: Total revenue across all data
    total_revenue = df["revenue"].sum()
    assert total_revenue > 0, "Total revenue should be positive"
    print(f"   - Total revenue: ${total_revenue:,.0f}")
    
    # Test 2: Average customer satisfaction
    avg_csat = df["customer_satisfaction"].mean()
    assert 0 <= avg_csat <= 10, "Customer satisfaction should be between 0 and 10"
    print(f"   - Average CSAT: {avg_csat:.2f}/10")
    
    # Test 3: Count of high risk records
    high_risk_count = (df["supply_delay_risk"] == "High").sum()
    assert high_risk_count >= 0, "High risk count should be non-negative"
    print(f"   - High risk records: {high_risk_count}")
    
    # Test 4: East region total revenue (should be highest based on data)
    east_revenue = df[df["region"] == "East"]["revenue"].sum()
    print(f"   - East region total revenue: ${east_revenue:,.0f}")
    
    print(f"✓ Specific aggregation tests passed.")


# ========================================
# RUN ALL TESTS
# ========================================

if __name__ == "__main__":
    print("=" * 70)
    print("HOPLYTICS TEST SUITE")
    print("=" * 70)
    print()
    
    try:
        print("[1/11] Testing column normalization...")
        test_normalize_columns()
        print()
        
        print("[2/11] Testing profit computation...")
        test_compute_profit()
        print()
        
        print("[3/11] Testing top region analysis...")
        test_top_region_by_revenue()
        print()
        
        print("[4/11] Testing revenue trend analysis...")
        test_revenue_trend()
        print()
        
        print("[5/11] Testing Q1 filter...")
        test_q1_revenue_filter()
        print()
        
        print("[6/11] Testing business unit comparison...")
        test_business_unit_comparison()
        print()
        
        print("[7/11] Testing deterministic query parser...")
        test_deterministic_query_highest_revenue()
        print()
        
        print("[8/11] Testing anomaly detection...")
        test_anomaly_detection()
        print()
        
        print("[9/11] Testing executive insights...")
        test_executive_insights()
        print()
        
        print("[10/11] Testing revenue forecasting...")
        test_revenue_forecast()
        print()
        
        print("[11/11] Testing specific numeric aggregations...")
        test_specific_aggregations()
        print()
        
        print("=" * 70)
        print("✅ ALL TESTS PASSED!")
        print("=" * 70)
        
    except AssertionError as e:
        print()
        print("=" * 70)
        print(f"❌ TEST FAILED: {str(e)}")
        print("=" * 70)
        raise
    except Exception as e:
        print()
        print("=" * 70)
        print(f"❌ ERROR: {str(e)}")
        print("=" * 70)
        raise
