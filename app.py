# """
# Hoplytics – Conversational Data Intelligence
# Premium Streamlit UI with deterministic analytics + optional Gemini action planning.

# Run locally:
#     streamlit run app.py
# """

# from __future__ import annotations

# import io
# import json
# import os
# import re
# import time
# from datetime import timedelta
# from typing import Any, Dict, List, Optional, Tuple

# import numpy as np
# import pandas as pd
# import plotly.express as px
# import plotly.graph_objects as go
# import streamlit as st
# import streamlit.components.v1 as components
# from sklearn.linear_model import LinearRegression


# # ============================================================
# # CONFIG / CONSTANTS
# # ============================================================

# APP_TITLE = "Hoplytics – Conversational Data Intelligence"
# APP_SUBTITLE = "Ask questions. Get answers. See charts."
# MAX_FILE_SIZE_MB = 15

# REQUIRED_MIN_COLUMNS = ["date", "revenue"]

# COLUMN_ALIASES = {
#     "date": ["date", "transaction_date", "day", "time", "timestamp", "booking_date"],
#     "region": ["region", "area", "territory", "zone"],
#     "city": ["city", "location", "destination", "place"],
#     "property_name": ["property_name", "property", "hotel", "hotel_name"],
#     "business_unit": ["business_unit", "unit", "department", "division", "bu"],
#     "product_line": ["product_line", "product", "category", "product_category"],
#     "revenue": ["revenue", "sales", "income", "total_revenue", "gross_revenue"],
#     "operational_cost": ["operational_cost", "cost", "expense", "operating_cost", "opex"],
#     "profit": ["profit", "net_profit", "net_income", "earnings"],
#     "customer_satisfaction": ["customer_satisfaction", "csat", "satisfaction", "satisfaction_score"],
#     "marketing_spend": ["marketing_spend", "marketing", "ad_spend", "marketing_cost"],
#     "employee_count": ["employee_count", "employees", "headcount", "staff"],
#     "supply_delay_risk": ["supply_delay_risk", "risk", "delay_risk", "supply_risk"],
#     "inventory_level": ["inventory_level", "inventory", "stock", "stock_level"],
#     "demand_forecast": ["demand_forecast", "forecast", "projected_demand", "demand"],
#     "occupancy_rate": ["occupancy_rate", "occupancy", "occupancy_pct"],
#     "adr": ["adr", "average_daily_rate", "avg_daily_rate"],
#     "revpar": ["revpar", "revenue_per_available_room", "rev_par"],
#     "booking_channel": ["booking_channel", "channel", "source", "booking_source"],
#     "cancellation_rate": ["cancellation_rate", "cancellation", "cancellations"],
#     "food_beverage_revenue": ["food_beverage_revenue", "f&b_revenue", "fnb_revenue", "fb_revenue"],
# }

# PALETTES = {
#     "dark": {
#         "bg": "#0D0D0D",
#         "surface": "#161616",
#         "border": "#262626",
#         "text_primary": "#FAFAFA",
#         "text_secondary": "#A3A3A3",
#         "text_muted": "#525252",
#         "chart_grid": "rgba(255,255,255,0.05)",
#         "nav_overlay": "rgba(13,13,13,0.72)",
#     },
#     "light": {
#         "bg": "#FAFAFA",
#         "surface": "#FFFFFF",
#         "border": "#E5E5E5",
#         "text_primary": "#0A0A0A",
#         "text_secondary": "#525252",
#         "text_muted": "#A3A3A3",
#         "chart_grid": "rgba(0,0,0,0.05)",
#         "nav_overlay": "rgba(250,250,250,0.78)",
#     },
# }

# ACCENT_PRIMARY = "#10B981"   # emerald
# ACCENT_SECONDARY = "#6366F1"  # indigo
# WARNING_COLOR = "#F59E0B"     # amber
# DANGER_COLOR = "#F43F5E"      # rose


# # ============================================================
# # OPTIONAL GEMINI SETUP
# # ============================================================

# GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
# _gemini_model = None
# _gemini_model_name = None
# if GEMINI_API_KEY:
#     try:
#         import google.generativeai as genai

#         genai.configure(api_key=GEMINI_API_KEY)
#         preferred_models = [
#             "models/gemini-2.5-flash",
#             "models/gemini-2.0-flash",
#             "models/gemini-flash-latest",
#             "models/gemini-pro-latest",
#         ]
#         available = {
#             m.name
#             for m in genai.list_models()
#             if "generateContent" in (getattr(m, "supported_generation_methods", []) or [])
#         }

#         chosen = next((m for m in preferred_models if m in available), None)
#         if chosen is None and available:
#             chosen = sorted(available)[0]
#         if chosen:
#             _gemini_model_name = chosen
#             _gemini_model = genai.GenerativeModel(chosen)
#     except Exception:
#         _gemini_model = None
#         _gemini_model_name = None


# # ============================================================
# # CORE DATA HELPERS (TEST-COMPATIBLE)
# # ============================================================

# def _slug(text: str) -> str:
#     return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


# def _dedupe_columns(df: pd.DataFrame) -> pd.DataFrame:
#     """Merge duplicate columns after normalization by taking first non-null values."""
#     if not df.columns.duplicated().any():
#         return df

#     merged = pd.DataFrame(index=df.index)
#     for col in pd.unique(df.columns):
#         cols = df.loc[:, df.columns == col]
#         if cols.shape[1] == 1:
#             merged[col] = cols.iloc[:, 0]
#         else:
#             base = cols.iloc[:, 0].copy()
#             for i in range(1, cols.shape[1]):
#                 base = base.combine_first(cols.iloc[:, i])
#             merged[col] = base
#     return merged


# def normalize_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str]]:
#     """Normalize CSV column names to canonical schema names."""
#     mapping: Dict[str, str] = {}
#     lookup = {_slug(c): c for c in df.columns}

#     for standard_col, aliases in COLUMN_ALIASES.items():
#         for alias in aliases:
#             key = _slug(alias)
#             if key in lookup:
#                 original = lookup[key]
#                 mapping[original] = standard_col
#                 break

#     normalized = df.rename(columns=mapping)
#     normalized = _dedupe_columns(normalized)
#     return normalized, mapping


# def _to_numeric(series: pd.Series) -> pd.Series:
#     if pd.api.types.is_numeric_dtype(series):
#         return series
#     cleaned = (
#         series.astype(str)
#         .str.replace(r"[₹$,]", "", regex=True)
#         .str.replace(r"\s+", "", regex=True)
#     )
#     return pd.to_numeric(cleaned, errors="coerce")


# def _infer_frequency(date_series: pd.Series) -> str:
#     ds = pd.to_datetime(date_series, errors="coerce").dropna().sort_values().drop_duplicates()
#     if len(ds) < 3:
#         return "M"
#     diffs = ds.diff().dropna().dt.days
#     median_gap = float(diffs.median()) if not diffs.empty else 30.0
#     return "D" if median_gap <= 2 else "M"


# def compute_profit(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
#     """Ensure profit exists; compute from revenue - operational_cost when missing."""
#     assumptions: List[str] = []

#     if "revenue" in df.columns:
#         df["revenue"] = _to_numeric(df["revenue"])
#     if "operational_cost" in df.columns:
#         df["operational_cost"] = _to_numeric(df["operational_cost"])
#     if "profit" in df.columns:
#         df["profit"] = _to_numeric(df["profit"])

#     if "profit" not in df.columns and {"revenue", "operational_cost"}.issubset(df.columns):
#         df["profit"] = df["revenue"] - df["operational_cost"]
#         assumptions.append("Computed `profit = revenue - operational_cost` because profit column was missing.")
#     elif {"profit", "revenue", "operational_cost"}.issubset(df.columns):
#         expected = df["revenue"] - df["operational_cost"]
#         mismatch = (df["profit"] - expected).abs().fillna(0)
#         if (mismatch > 1.0).any():
#             assumptions.append("Profit values differed from `revenue - operational_cost` for some rows.")

#     return df, assumptions


# def _apply_filters(df: pd.DataFrame, filters: Optional[Dict[str, Any]]) -> pd.DataFrame:
#     if not filters:
#         return df

#     out = df.copy()
#     for col, rule in filters.items():
#         if col not in out.columns:
#             continue
#         if isinstance(rule, dict) and "start" in rule and "end" in rule:
#             out = out[(out[col] >= rule["start"]) & (out[col] <= rule["end"])]
#         elif isinstance(rule, tuple) and len(rule) == 2:
#             op, val = rule
#             if op == "<":
#                 out = out[out[col] < val]
#             elif op == "<=":
#                 out = out[out[col] <= val]
#             elif op == ">":
#                 out = out[out[col] > val]
#             elif op == ">=":
#                 out = out[out[col] >= val]
#         else:
#             out = out[out[col] == rule]
#     return out


# def analyze_top_by(
#     df: pd.DataFrame,
#     metric: str,
#     by: str,
#     n: int = 1,
#     filters: Optional[Dict[str, Any]] = None,
# ) -> Tuple[pd.Series, str]:
#     temp = _apply_filters(df, filters)
#     if metric not in temp.columns:
#         return pd.Series(dtype=float), f"Metric '{metric}' is missing."
#     if by not in temp.columns:
#         return pd.Series(dtype=float), f"Grouping column '{by}' is missing."

#     grouped = temp.groupby(by, dropna=False)[metric].sum().sort_values(ascending=False).head(n)
#     expl = f"I grouped {metric} by {by} and summed values"
#     if filters:
#         expl += " after applying filters"
#     return grouped, expl


# def trend_analysis(df: pd.DataFrame, metric: str, period: str = "M") -> Tuple[Optional[pd.DataFrame], str]:
#     if "date" not in df.columns:
#         return None, "Date column not found."
#     if metric not in df.columns:
#         return None, f"Metric '{metric}' not found."

#     temp = df[["date", metric]].copy().dropna()
#     temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
#     temp = temp.dropna(subset=["date"])

#     if temp.empty:
#         return None, "No valid date rows available."

#     ts = temp.groupby("date", as_index=False)[metric].sum().sort_values("date")
#     ts = ts.set_index("date").resample(period).sum().reset_index()
#     return ts, f"I aggregated {metric} over time at {period} frequency."


# def compare_groups(df: pd.DataFrame, metric: str, by: str) -> Tuple[Optional[pd.DataFrame], str]:
#     if metric not in df.columns:
#         return None, f"Metric '{metric}' not found."
#     if by not in df.columns:
#         return None, f"Grouping column '{by}' not found."

#     grouped = df.groupby(by, dropna=False)[metric].sum().sort_values(ascending=False)
#     avg = grouped.mean()
#     pct_vs_avg = ((grouped - avg) / avg * 100).replace([np.inf, -np.inf], 0).fillna(0)
#     result = pd.DataFrame({metric: grouped, "pct_vs_avg": pct_vs_avg.round(2)})
#     return result, f"I compared {metric} by {by} and computed % difference vs group average."


# def anomaly_check(df: pd.DataFrame, metric: str) -> Tuple[pd.DataFrame, str]:
#     if metric not in df.columns:
#         return pd.DataFrame(), f"Metric '{metric}' not found."

#     series = _to_numeric(df[metric]).dropna()
#     if series.empty:
#         return pd.DataFrame(), f"No numeric values available for '{metric}'."

#     q1, q3 = series.quantile(0.25), series.quantile(0.75)
#     iqr = q3 - q1
#     lower = q1 - 1.5 * iqr
#     upper = q3 + 1.5 * iqr
#     anomalies = df[(df[metric] < lower) | (df[metric] > upper)].copy()
#     return anomalies, f"IQR bounds for {metric}: [{lower:,.2f}, {upper:,.2f}]"


# def detect_anomalies(df: pd.DataFrame, metrics=("revenue", "profit")) -> Dict[str, Tuple[pd.DataFrame, int]]:
#     output: Dict[str, Tuple[pd.DataFrame, int]] = {}
#     for m in metrics:
#         if m in df.columns:
#             anomalous, _ = anomaly_check(df, m)
#             output[m] = (anomalous, len(anomalous))
#     return output


# def generate_executive_summary(df: pd.DataFrame) -> Tuple[List[str], List[str]]:
#     insights: List[str] = []
#     assumptions: List[str] = []

#     if "revenue" in df.columns:
#         total_revenue = float(df["revenue"].sum())
#         insights.append(f"Total recorded revenue is {total_revenue:,.0f} across {len(df):,} records.")

#     by_col = next((c for c in ["city", "region", "business_unit", "property_name", "product_line"] if c in df.columns), None)
#     if by_col and "revenue" in df.columns:
#         top = df.groupby(by_col)["revenue"].sum().sort_values(ascending=False)
#         insights.append(f"Top {by_col.replace('_', ' ')} by revenue is {top.index[0]} at {top.iloc[0]:,.0f}.")

#     if "profit" in df.columns:
#         total_profit = float(df["profit"].sum())
#         margin = (total_profit / df["revenue"].sum() * 100) if df["revenue"].sum() else 0
#         insights.append(f"Aggregate profit is {total_profit:,.0f} with an overall margin of {margin:.1f}%.")

#     if "customer_satisfaction" in df.columns:
#         csat = float(df["customer_satisfaction"].mean())
#         insights.append(f"Average customer satisfaction is {csat:.2f}/10 based on available records.")

#     if "supply_delay_risk" in df.columns:
#         high = int((df["supply_delay_risk"].astype(str).str.lower() == "high").sum())
#         insights.append(f"High supply-delay risk appears in {high} records and should be monitored weekly.")

#     if "date" in df.columns and "revenue" in df.columns:
#         monthly = df.groupby(pd.Grouper(key="date", freq="M"))["revenue"].sum().dropna()
#         if len(monthly) >= 2:
#             growth = (monthly.iloc[-1] - monthly.iloc[0]) / monthly.iloc[0] * 100 if monthly.iloc[0] else 0
#             direction = "increased" if growth >= 0 else "decreased"
#             insights.append(f"Revenue has {direction} by {abs(growth):.1f}% from first to last observed month.")

#     if not insights:
#         insights.append("Dataset loaded, but not enough required metrics were found for executive insight generation.")
#         assumptions.append("Provide at least revenue/date columns for stronger insight quality.")

#     return insights, assumptions


# def forecast_revenue(
#     df: pd.DataFrame,
#     periods_ahead: int = 1,
# ) -> Tuple[Optional[Dict[str, Any]], Optional[pd.DataFrame], Optional[str]]:
#     if "date" not in df.columns or "revenue" not in df.columns:
#         return None, None, None

#     temp = df[["date", "revenue"]].copy().dropna()
#     temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
#     temp = temp.dropna(subset=["date"]).sort_values("date")
#     if temp.empty:
#         return None, None, None

#     freq = _infer_frequency(temp["date"])
#     ts = temp.groupby("date", as_index=False)["revenue"].sum().sort_values("date")

#     if len(ts) < 3:
#         return None, ts, freq

#     ts["t"] = np.arange(len(ts))
#     X = ts[["t"]].values
#     y = ts["revenue"].values

#     model = LinearRegression()
#     model.fit(X, y)
#     r2 = float(np.clip(model.score(X, y), 0.0, 1.0))

#     future_t = np.arange(len(ts), len(ts) + periods_ahead).reshape(-1, 1)
#     preds = model.predict(future_t)

#     residuals = y - model.predict(X)
#     resid_std = float(np.std(residuals)) if len(residuals) > 1 else 0.0

#     last_date = ts["date"].max()
#     delta = timedelta(days=1 if freq == "D" else 30)
#     future_dates = [last_date + delta * i for i in range(1, periods_ahead + 1)]

#     forecast_df = pd.DataFrame(
#         {
#             "date": future_dates,
#             "prediction": preds,
#             "upper": preds + 1.96 * resid_std,
#             "lower": preds - 1.96 * resid_std,
#         }
#     )

#     result = {
#         "prediction": float(preds[0]),
#         "next_date": future_dates[0],
#         "confidence": r2,
#         "upper": float(forecast_df["upper"].iloc[0]),
#         "lower": float(forecast_df["lower"].iloc[0]),
#         "trend": "growing" if model.coef_[0] >= 0 else "declining",
#         "slope": float(model.coef_[0]),
#         "forecast_df": forecast_df,
#     }

#     return result, ts[["date", "revenue"]], freq


# # ============================================================
# # QUERY LAYER (LLM + DETERMINISTIC)
# # ============================================================

# def _sanitize_text(text: str) -> str:
#     return re.sub(r"[^\w\s<>=\-.,?%]", " ", str(text)).strip()


# def _pick_metric(q: str, df: pd.DataFrame) -> str:
#     candidates = [
#         ("profit", ["profit", "margin"]),
#         ("customer_satisfaction", ["csat", "satisfaction", "experience"]),
#         ("occupancy_rate", ["occupancy"]),
#         ("adr", ["adr", "average daily rate"]),
#         ("revpar", ["revpar"]),
#         ("marketing_spend", ["marketing", "ad spend"]),
#         ("inventory_level", ["inventory"]),
#         ("revenue", ["revenue", "sales", "income"]),
#     ]
#     for metric, words in candidates:
#         if metric in df.columns and any(w in q for w in words):
#             return metric
#     return "revenue" if "revenue" in df.columns else next((c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])), "revenue")


# def _pick_group_column(q: str, df: pd.DataFrame) -> str:
#     if "city" in q and "city" in df.columns:
#         return "city"
#     if "region" in q and "region" in df.columns:
#         return "region"
#     if ("business" in q or "unit" in q) and "business_unit" in df.columns:
#         return "business_unit"
#     if "product" in q and "product_line" in df.columns:
#         return "product_line"
#     if ("property" in q or "hotel" in q) and "property_name" in df.columns:
#         return "property_name"
#     if "channel" in q and "booking_channel" in df.columns:
#         return "booking_channel"

#     fallback = ["region", "city", "business_unit", "product_line", "property_name"]
#     return next((c for c in fallback if c in df.columns), df.columns[0])


# def _extract_time_filter(q: str, df: pd.DataFrame) -> Tuple[Optional[Dict[str, Any]], List[str]]:
#     assumptions: List[str] = []
#     if "date" not in df.columns:
#         return None, assumptions

#     date_min = pd.to_datetime(df["date"], errors="coerce").min()
#     date_max = pd.to_datetime(df["date"], errors="coerce").max()

#     if pd.isna(date_min) or pd.isna(date_max):
#         return None, assumptions

#     quarter_map = {
#         "q1": (1, 3),
#         "q2": (4, 6),
#         "q3": (7, 9),
#         "q4": (10, 12),
#     }

#     for qtr, (start_m, end_m) in quarter_map.items():
#         if qtr in q:
#             year = int(date_max.year)
#             start = pd.Timestamp(year=year, month=start_m, day=1)
#             end = (pd.Timestamp(year=year, month=end_m, day=1) + pd.offsets.MonthEnd(0))
#             assumptions.append(f"Interpreted {qtr.upper()} as {start.date()} to {end.date()}.")
#             return {"date": {"start": start, "end": end}}, assumptions

#     if "last 12 months" in q:
#         end = date_max
#         start = end - pd.DateOffset(months=12)
#         assumptions.append(f"Used rolling last 12 months: {start.date()} to {end.date()}.")
#         return {"date": {"start": start, "end": end}}, assumptions

#     return None, assumptions


# def _extract_numeric_filter(q: str, df: pd.DataFrame) -> Dict[str, Tuple[str, float]]:
#     filters: Dict[str, Tuple[str, float]] = {}

#     pattern = r"(inventory|inventory_level|revenue|profit|occupancy|occupancy_rate)\s*(<=|>=|<|>)\s*(\d+(?:\.\d+)?)"
#     matches = re.findall(pattern, q)
#     for metric_raw, op, val in matches:
#         metric_raw = metric_raw.lower()
#         val_num = float(val)

#         if metric_raw in ("inventory", "inventory_level") and "inventory_level" in df.columns:
#             filters["inventory_level"] = (op, val_num)
#         elif metric_raw in ("occupancy", "occupancy_rate") and "occupancy_rate" in df.columns:
#             filters["occupancy_rate"] = (op, val_num)
#         elif metric_raw in ("revenue", "profit") and metric_raw in df.columns:
#             filters[metric_raw] = (op, val_num)

#     return filters


# def _generate_action_plan_with_llm(question: str, df: pd.DataFrame) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
#     if _gemini_model is None:
#         return None, "Gemini API key is not configured."

#     schema = {
#         "intent": "top|trend|compare|filter",
#         "metric": "column name",
#         "group_by": "column name",
#         "sort": "desc|asc",
#         "limit": 1,
#         "filters": {"column": "value or numeric rule"},
#         "time_filter": {"quarter": "Q1/Q2/Q3/Q4 or null", "last_months": "int or null"},
#     }

#     prompt = f"""
# You are a strict analytics planner. Output ONLY valid JSON (no markdown) with this schema:
# {json.dumps(schema)}

# Question: {question}
# Available columns: {', '.join(df.columns)}
# """

#     try:
#         raw = _gemini_model.generate_content(prompt).text.strip()
#         start = raw.find("{")
#         end = raw.rfind("}")
#         if start == -1 or end == -1:
#             return None, "LLM response did not contain JSON."
#         obj = json.loads(raw[start : end + 1])
#         return obj, None
#     except Exception as exc:
#         return None, f"LLM planning failed: {exc}"


# def _validate_action_plan(plan: Dict[str, Any], df: pd.DataFrame) -> Tuple[Dict[str, Any], List[str]]:
#     assumptions: List[str] = []
#     out = dict(plan)

#     metric = out.get("metric")
#     if metric not in df.columns:
#         inferred = _pick_metric(json.dumps(plan).lower(), df)
#         out["metric"] = inferred
#         assumptions.append(f"LLM metric '{metric}' not found; used '{inferred}'.")

#     group_by = out.get("group_by")
#     if group_by not in df.columns:
#         inferred_by = _pick_group_column(json.dumps(plan).lower(), df)
#         out["group_by"] = inferred_by
#         assumptions.append(f"LLM group_by '{group_by}' not found; used '{inferred_by}'.")

#     intent = str(out.get("intent", "")).lower()
#     if intent not in {"top", "trend", "compare", "filter"}:
#         out["intent"] = "top"
#         assumptions.append("LLM intent invalid; defaulted to 'top'.")

#     limit = out.get("limit", 1)
#     try:
#         out["limit"] = max(1, int(limit))
#     except Exception:
#         out["limit"] = 1

#     return out, assumptions


# def _execute_action_plan(df: pd.DataFrame, plan: Dict[str, Any]) -> Dict[str, Any]:
#     intent = plan.get("intent", "top")
#     metric = plan.get("metric", "revenue")
#     group_by = plan.get("group_by", "region")
#     limit = int(plan.get("limit", 1))

#     if intent == "trend":
#         ts, expl = trend_analysis(df, metric, period="M")
#         if ts is None:
#             return {
#                 "answer": "Unable to run trend analysis for this question.",
#                 "chart": None,
#                 "explanation": expl,
#                 "assumptions": ["LLM action plan execution failed."],
#                 "table": None,
#             }
#         fig = px.line(ts, x="date", y=metric)
#         answer = f"TL;DR: {metric.replace('_', ' ').title()} trend computed over {len(ts)} periods."
#         return {
#             "answer": answer,
#             "chart": fig,
#             "explanation": expl,
#             "assumptions": [],
#             "table": ts,
#         }

#     if intent == "compare":
#         comp, expl = compare_groups(df, metric, group_by)
#         if comp is None or comp.empty:
#             return {
#                 "answer": "Unable to compare groups for this question.",
#                 "chart": None,
#                 "explanation": expl,
#                 "assumptions": ["LLM compare plan returned an invalid grouping/metric."],
#                 "table": None,
#             }
#         fig = px.bar(comp.reset_index(), x=group_by, y=metric)
#         answer = f"TL;DR: Compared {metric.replace('_', ' ')} across {group_by.replace('_', ' ')}."
#         return {
#             "answer": answer,
#             "chart": fig,
#             "explanation": expl,
#             "assumptions": [],
#             "table": comp.reset_index(),
#         }

#     top, expl = analyze_top_by(df, metric=metric, by=group_by, n=limit)
#     if top.empty:
#         return {
#             "answer": "Unable to compute top result from current data.",
#             "chart": None,
#             "explanation": expl,
#             "assumptions": ["LLM top plan produced no rows."],
#             "table": None,
#         }

#     winner = top.index[0]
#     value = top.iloc[0]
#     fig = px.bar(top.reset_index(), x=group_by, y=metric)
#     answer = f"TL;DR: {winner} is top for {metric.replace('_', ' ')} at {value:,.0f}."
#     return {
#         "answer": answer,
#         "chart": fig,
#         "explanation": expl,
#         "assumptions": [],
#         "table": top.reset_index(),
#     }


# def parse_deterministic_query(df: pd.DataFrame, question: str) -> Dict[str, Any]:
#     q = _sanitize_text(question).lower()
#     assumptions: List[str] = []

#     time_filter, time_assumptions = _extract_time_filter(q, df)
#     assumptions.extend(time_assumptions)

#     metric = _pick_metric(q, df)
#     group_col = _pick_group_column(q, df)

#     # Explicit risk filter query
#     if "high risk" in q or ("supply" in q and "risk" in q):
#         if "supply_delay_risk" not in df.columns:
#             return {
#                 "answer": "TL;DR: Supply delay risk column is missing in this dataset.",
#                 "chart": None,
#                 "explanation": "Could not apply risk filter because `supply_delay_risk` was not found.",
#                 "assumptions": assumptions,
#                 "table": None,
#             }

#         filtered = df[df["supply_delay_risk"].astype(str).str.lower() == "high"].copy()
#         assumptions.append("Interpreted risk filter as supply_delay_risk = High.")

#         numeric_filters = _extract_numeric_filter(q, df)
#         for col, rule in numeric_filters.items():
#             filtered = _apply_filters(filtered, {col: rule})
#             assumptions.append(f"Applied numeric filter {col} {rule[0]} {rule[1]:g}.")

#         display_cols = [c for c in ["date", "region", "city", "business_unit", "product_line", "inventory_level", "revenue", "profit"] if c in filtered.columns]
#         table = filtered[display_cols].copy() if display_cols else filtered.copy()

#         if table.empty:
#             answer = "TL;DR: No records match the high-risk filter criteria."
#         else:
#             answer = f"TL;DR: Found {len(table)} high-risk records matching your conditions."

#         fig = None
#         if not table.empty:
#             by = group_col if group_col in table.columns else display_cols[1] if len(display_cols) > 1 else None
#             if by and "revenue" in table.columns:
#                 agg = table.groupby(by, as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
#                 fig = px.bar(agg, x=by, y="revenue")

#         return {
#             "answer": answer,
#             "chart": fig,
#             "explanation": "Filtered dataset by risk criteria and optional numeric constraints.",
#             "assumptions": assumptions,
#             "table": table,
#         }

#     # Trend intent
#     if any(t in q for t in ["trend", "over time", "monthly", "timeline", "last 12 months"]):
#         ts, expl = trend_analysis(_apply_filters(df, time_filter), metric, period="M")
#         if ts is None:
#             return {
#                 "answer": "TL;DR: Unable to compute trend because required columns are missing.",
#                 "chart": None,
#                 "explanation": expl,
#                 "assumptions": assumptions,
#                 "table": None,
#             }

#         rolling_std = ts[metric].rolling(3, min_periods=1).std().fillna(0)
#         ts["upper"] = ts[metric] + rolling_std
#         ts["lower"] = ts[metric] - rolling_std

#         fig = go.Figure()
#         fig.add_trace(go.Scatter(x=ts["date"], y=ts[metric], mode="lines", name="Value", line=dict(color=ACCENT_PRIMARY, width=3)))
#         fig.add_trace(go.Scatter(x=ts["date"], y=ts["upper"], mode="lines", name="Upper", line=dict(width=0), showlegend=False))
#         fig.add_trace(
#             go.Scatter(
#                 x=ts["date"],
#                 y=ts["lower"],
#                 mode="lines",
#                 name="Confidence Band",
#                 line=dict(width=0),
#                 fill="tonexty",
#                 fillcolor="rgba(16,185,129,0.15)",
#             )
#         )

#         answer = f"TL;DR: Generated {metric.replace('_', ' ')} trend for {len(ts)} time periods."
#         return {
#             "answer": answer,
#             "chart": fig,
#             "explanation": expl,
#             "assumptions": assumptions,
#             "table": ts,
#         }

#     # Compare intent
#     if any(t in q for t in ["compare", "versus", "vs", "breakdown"]):
#         comp, expl = compare_groups(_apply_filters(df, time_filter), metric, group_col)
#         if comp is None or comp.empty:
#             return {
#                 "answer": "TL;DR: Could not compare groups with current columns.",
#                 "chart": None,
#                 "explanation": expl,
#                 "assumptions": assumptions,
#                 "table": None,
#             }

#         comp_reset = comp.reset_index()
#         fig = px.bar(comp_reset, x=group_col, y=metric, color="pct_vs_avg", color_continuous_scale=[DANGER_COLOR, ACCENT_PRIMARY])
#         answer = f"TL;DR: Compared {metric.replace('_', ' ')} by {group_col.replace('_', ' ')}."
#         return {
#             "answer": answer,
#             "chart": fig,
#             "explanation": expl,
#             "assumptions": assumptions,
#             "table": comp_reset,
#         }

#     # Top / highest intent
#     top_words = ["highest", "top", "best", "most", "maximum", "lowest", "least", "worst"]
#     if any(t in q for t in top_words):
#         ascending = any(t in q for t in ["lowest", "least", "worst", "minimum"])

#         ranked, expl = analyze_top_by(_apply_filters(df, time_filter), metric, group_col, n=10)
#         if ranked.empty:
#             return {
#                 "answer": "TL;DR: Could not compute ranking with current dataset.",
#                 "chart": None,
#                 "explanation": expl,
#                 "assumptions": assumptions,
#                 "table": None,
#             }

#         ranked = ranked.sort_values(ascending=ascending)
#         pick_name = ranked.index[0]
#         pick_value = ranked.iloc[0]
#         descriptor = "lowest" if ascending else "highest"

#         ans = f"TL;DR: {pick_name} has the {descriptor} {metric.replace('_', ' ')} at {pick_value:,.0f}."
#         rank_df = ranked.reset_index().rename(columns={group_col: group_col, metric: metric})
#         fig = px.bar(rank_df.head(8), x=group_col, y=metric, color_discrete_sequence=[ACCENT_PRIMARY])
#         return {
#             "answer": ans,
#             "chart": fig,
#             "explanation": expl,
#             "assumptions": assumptions,
#             "table": rank_df,
#         }

#     # Generic fallback
#     return {
#         "answer": "TL;DR: I could not confidently parse that query. Try a top/trend/compare/risk query.",
#         "chart": None,
#         "explanation": "No deterministic query pattern matched.",
#         "assumptions": assumptions,
#         "table": None,
#     }


# def parse_query(df: pd.DataFrame, question: str) -> Dict[str, Any]:
#     """Primary query function: try LLM action plan first (if available), then deterministic fallback."""
#     safe_question = _sanitize_text(question)

#     llm_assumptions: List[str] = []
#     if _gemini_model is not None:
#         plan, llm_err = _generate_action_plan_with_llm(safe_question, df)
#         if plan:
#             validated, plan_assumptions = _validate_action_plan(plan, df)
#             llm_assumptions.extend(plan_assumptions)
#             result = _execute_action_plan(df, validated)
#             result["assumptions"] = llm_assumptions + result.get("assumptions", [])
#             result["action_plan"] = validated
#             return result
#         if llm_err:
#             llm_assumptions.append(llm_err)

#     deterministic = parse_deterministic_query(df, safe_question)
#     deterministic["assumptions"] = llm_assumptions + deterministic.get("assumptions", [])
#     deterministic["action_plan"] = {
#         "intent": "deterministic_fallback",
#         "reason": "Gemini unavailable or not confident",
#     }
#     return deterministic


# # ============================================================
# # CACHED LOADING
# # ============================================================

# @st.cache_data(show_spinner=False)
# def load_dataset(file_bytes: bytes, file_name: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
#     """Cached loader for uploaded CSV data."""
#     del file_name  # cache key includes bytes; name not needed for logic

#     raw_df = pd.read_csv(io.BytesIO(file_bytes))
#     raw_rows, raw_cols = raw_df.shape

#     df, mapping = normalize_columns(raw_df)

#     for num_col in [
#         "revenue",
#         "operational_cost",
#         "profit",
#         "customer_satisfaction",
#         "marketing_spend",
#         "employee_count",
#         "inventory_level",
#         "demand_forecast",
#         "occupancy_rate",
#         "adr",
#         "revpar",
#         "cancellation_rate",
#         "food_beverage_revenue",
#     ]:
#         if num_col in df.columns:
#             df[num_col] = _to_numeric(df[num_col])

#     if "date" in df.columns:
#         df["date"] = pd.to_datetime(df["date"], errors="coerce")

#     df, profit_assumptions = compute_profit(df)
#     df = df.dropna(how="all")

#     meta = {
#         "shape_before": (raw_rows, raw_cols),
#         "shape_after": df.shape,
#         "mapping": mapping,
#         "assumptions": profit_assumptions,
#         "frequency": _infer_frequency(df["date"]) if "date" in df.columns else None,
#     }
#     return df, meta


# # ============================================================
# # UI STYLING
# # ============================================================

# def inject_css(theme: str) -> None:
#     palette = PALETTES[theme]

#     css = f"""
#     <style>
#     @import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

#     :root {{
#       --bg-primary: {palette['bg']};
#       --bg-surface: {palette['surface']};
#       --border-color: {palette['border']};
#       --text-primary: {palette['text_primary']};
#       --text-secondary: {palette['text_secondary']};
#       --text-muted: {palette['text_muted']};
#       --accent-primary: {ACCENT_PRIMARY};
#       --accent-secondary: {ACCENT_SECONDARY};
#       --warning-color: {WARNING_COLOR};
#       --danger-color: {DANGER_COLOR};
#       --radius-sm: 8px;
#       --radius-md: 12px;
#       --radius-pill: 999px;
#       --grid-color: {palette['chart_grid']};
#       --nav-overlay: {palette['nav_overlay']};
#       --sidebar-width: 0px;
#     }}

#     * {{
#       transition: all 0.3s ease;
#       box-sizing: border-box;
#     }}

#     html, body, [class*="css"] {{
#       font-family: 'Geist', 'Space Grotesk', sans-serif;
#       color: var(--text-primary);
#     }}

#     body {{
#       background: var(--bg-primary);
#     }}

#     .stApp {{
#       background: var(--bg-primary);
#     }}

#     .block-container {{
#       max-width: 1280px;
#       padding-top: 5.25rem;
#       padding-bottom: 3rem;
#     }}

#     #MainMenu, footer, header {{
#       visibility: hidden;
#     }}

#     [data-testid="stSidebar"] {{
#       background: var(--bg-surface);
#       border-right: 1px solid var(--border-color);
#     }}

#     [data-testid="stSidebar"] * {{
#       color: var(--text-primary);
#     }}

#     .nav-shell {{
#       position: fixed;
#       top: 0;
#       left: var(--sidebar-width);
#       width: calc(100% - var(--sidebar-width));
#       height: 56px;
#       z-index: 999;
#       backdrop-filter: blur(14px);
#       background: var(--nav-overlay);
#       border-bottom: 1px solid var(--border-color);
#       display: grid;
#       grid-template-columns: auto 1fr auto;
#       align-items: center;
#       padding: 0 1rem;
#     }}

#     .nav-logo {{
#       display: inline-flex;
#       align-items: center;
#       gap: 0.55rem;
#       font-weight: 700;
#       font-size: 1.28rem;
#       justify-self: start;
#       color: var(--text-primary);
#       -webkit-text-fill-color: unset;
#       background: unset;
#       -webkit-background-clip: unset;
#       letter-spacing: 0.01em;
#     }}

#     .logo-mark {{
#       width: 26px;
#       height: 26px;
#       border-radius: 50%;
#       background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
#       box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent-primary) 30%, var(--border-color));
#       position: relative;
#       flex: 0 0 26px;
#     }}

#     .logo-mark::before {{
#       content: "";
#       position: absolute;
#       width: 9px;
#       height: 9px;
#       border-radius: 50%;
#       top: 3px;
#       right: 2px;
#       background: var(--bg-surface);
#       opacity: 0.9;
#     }}

#     .logo-text {{
#       font-family: 'Space Grotesk', 'Geist', sans-serif;
#       background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
#       -webkit-background-clip: text;
#       -webkit-text-fill-color: transparent;
#     }}

#     .nav-tag {{
#       justify-self: center;
#       color: var(--text-secondary);
#       font-size: 0.92rem;
#     }}

#     .theme-toggle {{
#       justify-self: end;
#       height: 36px;
#       min-width: 36px;
#       border-radius: var(--radius-pill);
#       border: 1px solid var(--border-color);
#       background: var(--bg-surface);
#       display: inline-flex;
#       align-items: center;
#       justify-content: center;
#       text-decoration: none;
#       color: var(--text-primary);
#       font-size: 1rem;
#       padding: 0 0.8rem;
#     }}

#     .theme-toggle:hover {{
#       border-color: var(--accent-primary);
#       box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent-primary) 20%, transparent);
#     }}

#     .hero-wrap {{
#       border-radius: var(--radius-md);
#       border: 1px solid var(--border-color);
#       padding: 4rem 1.5rem 3rem;
#       position: relative;
#       overflow: hidden;
#       background: var(--bg-surface);
#       animation: fadeUp 0.8s ease;
#       margin-bottom: 2rem;
#     }}

#     .hero-wrap::before {{
#       content: "";
#       position: absolute;
#       inset: -30% -20%;
#       background:
#         radial-gradient(circle at 20% 30%, color-mix(in srgb, var(--accent-primary) 24%, transparent) 0%, transparent 50%),
#         radial-gradient(circle at 80% 30%, color-mix(in srgb, var(--accent-secondary) 26%, transparent) 0%, transparent 52%),
#         radial-gradient(circle at 50% 80%, color-mix(in srgb, var(--warning-color) 16%, transparent) 0%, transparent 56%);
#       animation: meshShift 12s ease-in-out infinite;
#       z-index: 0;
#       pointer-events: none;
#     }}

#     .hero-content {{
#       position: relative;
#       z-index: 1;
#       text-align: center;
#     }}

#     .hero-brand {{
#       display: inline-flex;
#       align-items: center;
#       justify-content: center;
#       gap: 0.7rem;
#       margin-bottom: 0.4rem;
#       animation: fadeIn 0.8s ease;
#     }}

#     .hero-mark {{
#       width: 40px;
#       height: 40px;
#       border-radius: 12px;
#       background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
#       box-shadow: 0 10px 28px color-mix(in srgb, var(--accent-primary) 30%, transparent);
#       position: relative;
#       overflow: hidden;
#     }}

#     .hero-mark::before {{
#       content: "";
#       position: absolute;
#       width: 12px;
#       height: 12px;
#       border-radius: 50%;
#       right: 4px;
#       top: 4px;
#       background: color-mix(in srgb, var(--bg-surface) 92%, transparent);
#     }}

#     .hero-title {{
#       font-family: 'Space Grotesk', 'Geist', sans-serif;
#       font-weight: 700;
#       font-size: clamp(2.4rem, 6vw, 4rem);
#       line-height: 1.1;
#       letter-spacing: -0.02em;
#       margin-bottom: 0.8rem;
#       color: var(--text-primary);
#       background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
#       -webkit-background-clip: text;
#       -webkit-text-fill-color: transparent;
#       animation: fadeIn 1s ease;
#     }}

#     .hero-subtitle {{
#       color: var(--text-secondary);
#       font-size: 1.12rem;
#       margin-bottom: 1rem;
#       animation: fadeUp 0.85s ease;
#     }}

#     .hero-badge {{
#       display: inline-flex;
#       align-items: center;
#       justify-content: center;
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-pill);
#       background: color-mix(in srgb, var(--bg-surface) 86%, transparent);
#       color: var(--text-secondary);
#       padding: 0.45rem 0.95rem;
#       font-size: 0.78rem;
#       text-transform: uppercase;
#       letter-spacing: 0.06em;
#     }}

#     .upload-shell {{
#       max-width: 600px;
#       margin: 1.25rem auto 2rem;
#       background: var(--bg-surface);
#       border: 2px dashed var(--accent-primary);
#       border-radius: var(--radius-md);
#       padding: 1rem 1rem 1.2rem;
#       box-shadow: 0 0 0 1px color-mix(in srgb, var(--border-color) 70%, transparent);
#     }}

#     .upload-shell:hover {{
#       box-shadow: 0 0 30px color-mix(in srgb, var(--accent-primary) 20%, transparent);
#       transform: translateY(-2px);
#     }}

#     .upload-caption {{
#       text-align: center;
#       color: var(--text-secondary);
#       font-size: 0.93rem;
#       margin-bottom: 0.7rem;
#     }}

#     .query-section-title {{
#       font-size: 1.05rem;
#       font-weight: 600;
#       letter-spacing: 0.02em;
#       margin: 1rem 0 0.65rem;
#       color: var(--text-primary);
#     }}

#     div[data-testid="stTextInput"] input {{
#       height: 56px !important;
#       border-radius: var(--radius-pill) !important;
#       border: 1px solid var(--border-color) !important;
#       background: var(--bg-surface) !important;
#       color: var(--text-primary) !important;
#       font-size: 1.03rem !important;
#       padding: 0 1.2rem !important;
#     }}

#     div[data-testid="stTextInput"] input:focus {{
#       border-color: var(--accent-primary) !important;
#       box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent-primary) 25%, transparent) !important;
#     }}

#     div[data-testid="stTextInput"] input::placeholder {{
#       color: var(--text-muted) !important;
#     }}

#     .chip-row {{
#       width: 100%;
#       margin-bottom: 0.5rem;
#     }}

#     .stButton > button {{
#       border-radius: var(--radius-pill) !important;
#       border: 1px solid var(--border-color) !important;
#       background: var(--bg-surface) !important;
#       color: var(--text-primary) !important;
#     }}

#     .stButton > button:hover {{
#       border-color: var(--accent-primary) !important;
#       background: color-mix(in srgb, var(--accent-primary) 10%, var(--bg-surface)) !important;
#     }}

#     .stButton > button:focus {{
#       box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent-primary) 30%, transparent) !important;
#       border-color: var(--accent-primary) !important;
#     }}

#     .insight-card {{
#       background: var(--bg-surface);
#       border: 1px solid var(--border-color);
#       border-left: 3px solid var(--accent-primary);
#       border-radius: var(--radius-md);
#       padding: 1rem 1.1rem;
#       margin: 0.9rem 0 1rem;
#       animation: slideInLeft 0.4s ease;
#     }}

#     .insight-label {{
#       color: var(--accent-primary);
#       font-size: 0.74rem;
#       letter-spacing: 0.1em;
#       text-transform: uppercase;
#       font-weight: 600;
#       margin-bottom: 0.45rem;
#     }}

#     .insight-text {{
#       color: var(--text-primary);
#       font-size: 1.3rem;
#       line-height: 1.4;
#       font-weight: 600;
#       margin-bottom: 0.42rem;
#     }}

#     .insight-meta {{
#       display: flex;
#       justify-content: space-between;
#       align-items: center;
#       gap: 0.5rem;
#       flex-wrap: wrap;
#       color: var(--text-secondary);
#       font-size: 0.9rem;
#     }}

#     .time-chip {{
#       padding: 0.22rem 0.62rem;
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-pill);
#       color: var(--text-secondary);
#       font-size: 0.78rem;
#       white-space: nowrap;
#     }}

#     .chart-shell {{
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-md);
#       background: var(--bg-surface);
#       padding: 0.25rem 0.4rem;
#       box-shadow: 0 8px 24px color-mix(in srgb, var(--bg-primary) 45%, transparent);
#       margin-bottom: 1rem;
#     }}

#     .brief-card {{
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-md);
#       background: var(--bg-surface);
#       padding: 0.9rem;
#       min-height: 138px;
#       animation: fadeIn 0.55s ease;
#     }}

#     .brief-card:hover {{
#       border-color: var(--accent-primary);
#       transform: translateY(-4px);
#     }}

#     .brief-icon {{
#       font-size: 1.4rem;
#       margin-bottom: 0.3rem;
#     }}

#     .brief-metric {{
#       font-family: 'Geist Mono', 'Geist', 'Space Grotesk', monospace;
#       color: var(--text-primary);
#       font-size: 1.15rem;
#       font-weight: 700;
#       margin-bottom: 0.2rem;
#     }}

#     .brief-label {{
#       font-size: 0.72rem;
#       text-transform: uppercase;
#       letter-spacing: 0.08em;
#       color: var(--text-secondary);
#       margin-bottom: 0.2rem;
#     }}

#     .brief-sub {{
#       font-size: 0.85rem;
#       color: var(--text-muted);
#       line-height: 1.35;
#     }}

#     .risk-banner {{
#       display: flex;
#       gap: 0.7rem;
#       align-items: center;
#       flex-wrap: wrap;
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-md);
#       background: var(--bg-surface);
#       padding: 0.75rem 0.8rem;
#       margin: 0.6rem 0 1.1rem;
#     }}

#     .risk-pill {{
#       border-radius: var(--radius-pill);
#       font-size: 0.8rem;
#       font-weight: 600;
#       padding: 0.24rem 0.62rem;
#       display: inline-flex;
#       gap: 0.35rem;
#       align-items: center;
#       border: 1px solid transparent;
#     }}

#     .risk-pill.low {{
#       background: color-mix(in srgb, var(--accent-primary) 18%, var(--bg-surface));
#       border-color: color-mix(in srgb, var(--accent-primary) 40%, var(--bg-surface));
#       color: var(--text-primary);
#     }}

#     .risk-pill.medium {{
#       background: color-mix(in srgb, var(--warning-color) 18%, var(--bg-surface));
#       border-color: color-mix(in srgb, var(--warning-color) 42%, var(--bg-surface));
#       color: var(--text-primary);
#     }}

#     .risk-pill.high {{
#       background: color-mix(in srgb, var(--danger-color) 18%, var(--bg-surface));
#       border-color: color-mix(in srgb, var(--danger-color) 40%, var(--bg-surface));
#       color: var(--text-primary);
#     }}

#     .risk-count {{
#       border-radius: var(--radius-pill);
#       border: 1px solid var(--border-color);
#       padding: 0.1rem 0.42rem;
#       font-size: 0.72rem;
#       color: var(--text-secondary);
#       background: var(--bg-surface);
#     }}

#     .forecast-tile {{
#       background: var(--bg-surface);
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-md);
#       padding: 0.8rem;
#       margin-bottom: 0.7rem;
#     }}

#     .forecast-label {{
#       color: var(--text-muted);
#       font-size: 0.72rem;
#       text-transform: uppercase;
#       letter-spacing: 0.08em;
#       margin-bottom: 0.2rem;
#     }}

#     .forecast-value {{
#       font-family: 'Geist Mono', 'Geist', 'Space Grotesk', monospace;
#       font-weight: 700;
#       color: var(--text-primary);
#       font-size: 1.35rem;
#     }}

#     .welcome-wrap {{
#       animation: fadeUp 0.8s ease;
#       margin-top: 0.6rem;
#     }}

#     .welcome-msg {{
#       text-align: center;
#       color: var(--text-secondary);
#       font-size: 1rem;
#       margin: 0.5rem 0 1.2rem;
#     }}

#     .welcome-feature {{
#       border: 1px solid var(--border-color);
#       border-radius: var(--radius-md);
#       background: var(--bg-surface);
#       padding: 0.9rem;
#       text-align: center;
#       min-height: 130px;
#     }}

#     .welcome-feature h4 {{
#       margin: 0.35rem 0;
#       color: var(--text-primary);
#       font-size: 1rem;
#     }}

#     .welcome-feature p {{
#       margin: 0;
#       color: var(--text-secondary);
#       font-size: 0.86rem;
#       line-height: 1.4;
#     }}

#     .stDownloadButton > button {{
#       border-radius: var(--radius-pill) !important;
#       border: 1px solid var(--border-color) !important;
#       background: var(--bg-surface) !important;
#       color: var(--text-primary) !important;
#     }}

#     @keyframes fadeUp {{
#       from {{ opacity: 0; transform: translateY(18px); }}
#       to {{ opacity: 1; transform: translateY(0); }}
#     }}

#     @keyframes fadeIn {{
#       from {{ opacity: 0; }}
#       to {{ opacity: 1; }}
#     }}

#     @keyframes slideInLeft {{
#       from {{ opacity: 0; transform: translateX(-20px); }}
#       to {{ opacity: 1; transform: translateX(0); }}
#     }}

#     @keyframes countUp {{
#       from {{ opacity: 0.15; transform: translateY(6px); }}
#       to {{ opacity: 1; transform: translateY(0); }}
#     }}

#     @keyframes meshShift {{
#       0%, 100% {{ transform: translate3d(0, 0, 0) scale(1); }}
#       33% {{ transform: translate3d(4%, -3%, 0) scale(1.04); }}
#       66% {{ transform: translate3d(-3%, 4%, 0) scale(0.98); }}
#     }}

#     @media (max-width: 1280px) {{
#       .block-container {{
#         max-width: 100%;
#       }}
#     }}
#     </style>
#     """

#     st.markdown(css, unsafe_allow_html=True)


# # ============================================================
# # UI RENDERERS
# # ============================================================

# def sync_sidebar_width() -> None:
#     """
#     Sync Streamlit sidebar width into CSS var so fixed top nav does not hide logo
#     behind the sidebar in both light and dark themes.
#     """
#     components.html(
#         """
#         <script>
#         (function () {
#           const root = window.parent.document.documentElement;
#           const sidebar = window.parent.document.querySelector('[data-testid="stSidebar"]');
#           const apply = () => {
#             if (!sidebar) {
#               root.style.setProperty('--sidebar-width', '0px');
#               return;
#             }
#             const isExpanded = sidebar.getAttribute('aria-expanded') === 'true';
#             const width = isExpanded ? `${Math.round(sidebar.getBoundingClientRect().width)}px` : '0px';
#             root.style.setProperty('--sidebar-width', width);
#           };
#           apply();
#           const obs = new MutationObserver(apply);
#           obs.observe(window.parent.document.body, { attributes: true, childList: true, subtree: true });
#           window.addEventListener('resize', apply);
#         })();
#         </script>
#         """,
#         height=0,
#         scrolling=False,
#     )


# def render_nav(theme: str) -> None:
#     next_theme = "light" if theme == "dark" else "dark"
#     icon = "🌙" if theme == "dark" else "☀️"

#     st.markdown(
#         f"""
#         <div class="nav-shell">
#           <div class="nav-logo">
#             <span class="logo-mark"></span>
#             <span class="logo-text">Hoplytics</span>
#           </div>
#           <div class="nav-tag">Talk to your enterprise data. Instantly.</div>
#           <a href="?theme={next_theme}" class="theme-toggle" title="Toggle theme">{icon}</a>
#         </div>
#         """,
#         unsafe_allow_html=True,
#     )


# def render_hero() -> None:
#     st.markdown(
#         """
#         <section class="hero-wrap">
#           <div class="hero-content">
#             <div class="hero-brand">
#               <span class="hero-mark"></span>
#               <span class="logo-text" style="font-size:1.25rem;">Hoplytics</span>
#             </div>
#             <h1 class="hero-title">Conversational Analytics</h1>
#             <p class="hero-subtitle">Talk to your enterprise data. Instantly.</p>
#             <span class="hero-badge">Built for Rabbitt AI · AI PM Challenge</span>
#           </div>
#         </section>
#         """,
#         unsafe_allow_html=True,
#     )


# def render_upload_zone() -> Optional[Any]:
#     col_l, col_c, col_r = st.columns([1, 2, 1])
#     uploaded = None
#     with col_c:
#         st.markdown('<div class="upload-shell">', unsafe_allow_html=True)
#         st.markdown('<div class="upload-caption">Upload CSV file to begin analysis</div>', unsafe_allow_html=True)
#         uploaded = st.file_uploader("", type=["csv"], label_visibility="collapsed")
#         st.markdown("</div>", unsafe_allow_html=True)
#     return uploaded


# def render_welcome_state() -> None:
#     st.markdown('<div class="welcome-wrap">', unsafe_allow_html=True)
#     st.markdown('<div class="welcome-msg">Start by uploading your CSV or using the sample dataset.</div>', unsafe_allow_html=True)
#     c1, c2, c3 = st.columns(3)
#     with c1:
#         st.markdown(
#             """
#             <div class="welcome-feature">
#               <div style="font-size:1.5rem;">⚡</div>
#               <h4>Conversational Queries</h4>
#               <p>Ask plain-English questions and get exact numeric answers in seconds.</p>
#             </div>
#             """,
#             unsafe_allow_html=True,
#         )
#     with c2:
#         st.markdown(
#             """
#             <div class="welcome-feature">
#               <div style="font-size:1.5rem;">📊</div>
#               <h4>Auto Visuals</h4>
#               <p>Bar, trend, and scatter charts are selected automatically from query intent.</p>
#             </div>
#             """,
#             unsafe_allow_html=True,
#         )
#     with c3:
#         st.markdown(
#             """
#             <div class="welcome-feature">
#               <div style="font-size:1.5rem;">🧠</div>
#               <h4>Exec Briefing</h4>
#               <p>Anomalies, risk radar, and forecast tiles for decision-ready summaries.</p>
#             </div>
#             """,
#             unsafe_allow_html=True,
#         )
#     st.markdown("</div>", unsafe_allow_html=True)


# def _format_kpi(value: float, kind: str) -> str:
#     if kind == "currency":
#         if abs(value) >= 1_000_000:
#             return f"₹{value/1_000_000:.2f}M"
#         return f"₹{value:,.0f}"
#     if kind == "percent":
#         return f"{value:.1f}%"
#     if kind == "csat":
#         return f"{value:.2f}/10"
#     return f"{int(value):,}"


# def render_kpis(df: pd.DataFrame, theme: str) -> None:
#     total_rev = float(df["revenue"].sum()) if "revenue" in df.columns else 0.0
#     total_profit = float(df["profit"].sum()) if "profit" in df.columns else 0.0
#     avg_csat = float(df["customer_satisfaction"].mean()) if "customer_satisfaction" in df.columns else 0.0

#     high_risk = 0
#     if "supply_delay_risk" in df.columns:
#         high_risk = int((df["supply_delay_risk"].astype(str).str.lower() == "high").sum())

#     palette = PALETTES[theme]
#     html = f"""
#     <html>
#       <head>
#         <style>
#           @import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&display=swap');
#           :root {{
#             --bg-surface: {palette['surface']};
#             --border-color: {palette['border']};
#             --text-primary: {palette['text_primary']};
#             --text-secondary: {palette['text_secondary']};
#             --accent-primary: {ACCENT_PRIMARY};
#             --accent-secondary: {ACCENT_SECONDARY};
#             --warning-color: {WARNING_COLOR};
#             --danger-color: {DANGER_COLOR};
#           }}
#           * {{ box-sizing: border-box; }}
#           body {{ margin: 0; background: transparent; font-family: Geist, sans-serif; }}
#           .grid {{
#             display: grid;
#             grid-template-columns: repeat(4, 1fr);
#             gap: 12px;
#           }}
#           .card {{
#             background: var(--bg-surface);
#             border: 1px solid var(--border-color);
#             border-radius: 12px;
#             padding: 12px;
#             min-height: 104px;
#             animation: fadeUp .45s ease;
#           }}
#           .card.one {{ border-top: 2px solid var(--accent-primary); }}
#           .card.two {{ border-top: 2px solid var(--accent-secondary); }}
#           .card.three {{ border-top: 2px solid var(--warning-color); }}
#           .card.four {{ border-top: 2px solid var(--danger-color); }}
#           .label {{
#             font-size: .67rem;
#             text-transform: uppercase;
#             letter-spacing: .08em;
#             color: var(--text-secondary);
#             margin-bottom: .35rem;
#           }}
#           .num {{
#             font-family: 'Geist Mono', Geist, monospace;
#             font-size: 1.35rem;
#             font-weight: 700;
#             color: var(--text-primary);
#             line-height: 1.2;
#           }}
#           .trend {{
#             margin-top: .35rem;
#             font-size: .76rem;
#             color: var(--text-secondary);
#           }}
#           @keyframes fadeUp {{
#             from {{ opacity: 0; transform: translateY(8px); }}
#             to {{ opacity: 1; transform: translateY(0px); }}
#           }}
#         </style>
#       </head>
#       <body>
#         <div class="grid">
#           <div class="card one">
#             <div class="label">Total Revenue</div>
#             <div class="num" data-target="{total_rev}" data-kind="currency">0</div>
#             <div class="trend">↗ aggregated</div>
#           </div>
#           <div class="card two">
#             <div class="label">Total Profit</div>
#             <div class="num" data-target="{total_profit}" data-kind="currency">0</div>
#             <div class="trend">↗ net</div>
#           </div>
#           <div class="card three">
#             <div class="label">Avg CSAT</div>
#             <div class="num" data-target="{avg_csat}" data-kind="csat">0</div>
#             <div class="trend">quality signal</div>
#           </div>
#           <div class="card four">
#             <div class="label">High Risk Count</div>
#             <div class="num" data-target="{high_risk}" data-kind="count">0</div>
#             <div class="trend">⚠ monitor</div>
#           </div>
#         </div>
#         <script>
#           const formatValue = (val, kind) => {{
#             if (kind === 'currency') {{
#               if (Math.abs(val) >= 1000000) return '₹' + (val/1000000).toFixed(2) + 'M';
#               return '₹' + Math.round(val).toLocaleString();
#             }}
#             if (kind === 'csat') return Number(val).toFixed(2) + '/10';
#             return Math.round(val).toLocaleString();
#           }};

#           const easeOut = (t) => 1 - Math.pow(1 - t, 3);
#           document.querySelectorAll('.num').forEach((el) => {{
#             const target = Number(el.dataset.target || 0);
#             const kind = el.dataset.kind || 'count';
#             const duration = 900;
#             const start = performance.now();

#             const step = (now) => {{
#               const progress = Math.min((now - start) / duration, 1);
#               const current = target * easeOut(progress);
#               el.textContent = formatValue(current, kind);
#               if (progress < 1) requestAnimationFrame(step);
#             }};
#             requestAnimationFrame(step);
#           }});
#         </script>
#       </body>
#     </html>
#     """

#     components.html(html, height=140, scrolling=False)


# def get_plotly_theme(theme: str) -> Dict[str, Any]:
#     palette = PALETTES[theme]
#     template = "plotly_dark" if theme == "dark" else "plotly_white"
#     return {
#         "template": template,
#         "paper_bgcolor": "rgba(0,0,0,0)",
#         "plot_bgcolor": "rgba(0,0,0,0)",
#         "font": {"family": "Geist, Space Grotesk, sans-serif", "color": palette["text_primary"]},
#         "xaxis": {"gridcolor": palette["chart_grid"], "zeroline": False},
#         "yaxis": {"gridcolor": palette["chart_grid"], "zeroline": False},
#         "margin": {"t": 48, "b": 36, "l": 40, "r": 20},
#     }


# def style_figure(fig: go.Figure, theme: str) -> go.Figure:
#     fig.update_layout(**get_plotly_theme(theme))
#     return fig


# def render_answer(result: Dict[str, Any], elapsed_ms: float) -> None:
#     expl = result.get("explanation", "")
#     answer = result.get("answer", "")

#     st.markdown(
#         f"""
#         <div class="insight-card">
#           <div class="insight-label">INSIGHT</div>
#           <div class="insight-text">{answer}</div>
#           <div class="insight-meta">
#             <div>{expl}</div>
#             <span class="time-chip">{elapsed_ms:.1f} ms</span>
#           </div>
#         </div>
#         """,
#         unsafe_allow_html=True,
#     )


# def render_quick_chips(df: pd.DataFrame) -> str:
#     if {"city", "occupancy_rate"}.issubset(df.columns):
#         quick = [
#             "Which city had the highest revenue in Q1?",
#             "Show revenue trend over last 12 months.",
#             "Compare occupancy rate by city.",
#             "Show high risk supply chain records.",
#             "Top business unit by profit.",
#         ]
#     else:
#         quick = [
#             "Which region had the highest revenue in Q1?",
#             "Show profit trend over time.",
#             "Compare revenue by product line.",
#             "Show high risk supply chain records.",
#             "Top business unit by profit.",
#         ]

#     st.markdown('<div class="chip-row"></div>', unsafe_allow_html=True)
#     cols = st.columns(5)
#     chosen = st.session_state.get("question", "")
#     for i, q in enumerate(quick):
#         with cols[i]:
#             if st.button(q, key=f"chip_{i}", use_container_width=True):
#                 chosen = q
#     return chosen


# def render_risk_radar(df: pd.DataFrame) -> None:
#     low = med = high = 0
#     if "supply_delay_risk" in df.columns:
#         risk = df["supply_delay_risk"].astype(str).str.lower()
#         low = int((risk == "low").sum())
#         med = int((risk == "medium").sum())
#         high = int((risk == "high").sum())

#     st.markdown(
#         f"""
#         <div class="risk-banner">
#           <span class="risk-pill low">Low <span class="risk-count">{low}</span></span>
#           <span class="risk-pill medium">Medium <span class="risk-count">{med}</span></span>
#           <span class="risk-pill high">High <span class="risk-count">{high}</span></span>
#         </div>
#         """,
#         unsafe_allow_html=True,
#     )


# def render_exec_briefing(df: pd.DataFrame) -> None:
#     insights, _ = generate_executive_summary(df)

#     cards = []
#     for item in insights[:6]:
#         icon = "📌"
#         label = "Insight"
#         metric = item
#         subtext = "Derived from current dataset"

#         if item.lower().startswith("total recorded revenue"):
#             icon, label = "💰", "Revenue"
#             metric = item.split(" is ")[-1].split(" across")[0]
#             subtext = "Aggregate business volume"
#         elif "top" in item.lower() and "revenue" in item.lower():
#             icon, label = "🏆", "Top Performer"
#             metric = item.split(" is ")[-1].split(" at")[0]
#             subtext = item.split(" at ")[-1].replace(".", "") if " at " in item else "Lead segment"
#         elif "profit" in item.lower() and "margin" in item.lower():
#             icon, label = "📈", "Profit"
#             metric = item.split(" is ")[-1].split(" with")[0]
#             subtext = item.split("with ")[-1].replace(".", "") if "with " in item else "Margin profile"
#         elif "satisfaction" in item.lower():
#             icon, label = "⭐", "CSAT"
#             metric = item.split(" is ")[-1].replace(".", "")
#             subtext = "Customer sentiment"
#         elif "risk" in item.lower():
#             icon, label = "⚠️", "Risk"
#             metric = item.split(" in ")[-1].split(" records")[0] + " records"
#             subtext = "Operational risk load"

#         cards.append((icon, metric, label, subtext))

#     rows = [cards[i : i + 3] for i in range(0, len(cards), 3)]
#     for row in rows:
#         cols = st.columns(3)
#         for idx, card in enumerate(row):
#             icon, metric, label, sub = card
#             with cols[idx]:
#                 st.markdown(
#                     f"""
#                     <div class="brief-card">
#                       <div class="brief-icon">{icon}</div>
#                       <div class="brief-metric">{metric}</div>
#                       <div class="brief-label">{label}</div>
#                       <div class="brief-sub">{sub}</div>
#                     </div>
#                     """,
#                     unsafe_allow_html=True,
#                 )


# def render_forecast(df: pd.DataFrame, theme: str) -> None:
#     forecast_result, ts, freq = forecast_revenue(df, periods_ahead=3)
#     if not forecast_result or ts is None:
#         st.info("Not enough date/revenue data for forecasting.")
#         return

#     left, right = st.columns([1, 2])
#     with left:
#         st.markdown(
#             f"""
#             <div class="forecast-tile">
#               <div class="forecast-label">Next Forecast</div>
#               <div class="forecast-value">₹{forecast_result['prediction']:,.0f}</div>
#             </div>
#             <div class="forecast-tile">
#               <div class="forecast-label">Model Confidence (R²)</div>
#               <div class="forecast-value">{forecast_result['confidence']:.2f}</div>
#             </div>
#             <div class="forecast-tile">
#               <div class="forecast-label">Detected Trend ({freq})</div>
#               <div class="forecast-value">{'↗' if forecast_result['trend']=='growing' else '↘'} {forecast_result['trend'].title()}</div>
#             </div>
#             """,
#             unsafe_allow_html=True,
#         )

#     with right:
#         fc = forecast_result["forecast_df"].copy()

#         fig = go.Figure()
#         fig.add_trace(
#             go.Scatter(
#                 x=ts["date"],
#                 y=ts["revenue"],
#                 name="Historical",
#                 mode="lines",
#                 line=dict(color=ACCENT_PRIMARY, width=3),
#             )
#         )
#         fig.add_trace(
#             go.Scatter(
#                 x=fc["date"],
#                 y=fc["prediction"],
#                 name="Forecast",
#                 mode="lines",
#                 line=dict(color=ACCENT_SECONDARY, width=3, dash="dash"),
#             )
#         )
#         fig.add_trace(
#             go.Scatter(
#                 x=list(fc["date"]) + list(fc["date"])[::-1],
#                 y=list(fc["upper"]) + list(fc["lower"])[::-1],
#                 fill="toself",
#                 fillcolor="rgba(99,102,241,0.18)",
#                 line=dict(color="rgba(0,0,0,0)"),
#                 name="Confidence Band",
#             )
#         )

#         st.markdown('<div class="chart-shell">', unsafe_allow_html=True)
#         st.plotly_chart(style_figure(fig, theme), use_container_width=True)
#         st.markdown("</div>", unsafe_allow_html=True)


# def render_sidebar() -> None:
#     with st.sidebar:
#         st.markdown("### Sample Queries")
#         samples = [
#             "Which region had the highest revenue in Q1?",
#             "Show revenue trend over last 12 months.",
#             "Compare profit by business unit.",
#             "Show cities with supply delay risk = High and inventory < 2000.",
#             "Top business unit by profit.",
#         ]
#         for s in samples:
#             if st.button(s, key=f"side_{hash(s)}", use_container_width=True):
#                 st.session_state["question"] = s

#         st.markdown("---")
#         st.markdown("### Sample Dataset")

#         for name in ["enterprise_ops.csv", "lemon_tree_operations.csv"]:
#             if os.path.exists(name):
#                 with open(name, "rb") as f:
#                     st.download_button(
#                         f"Download {name}",
#                         data=f,
#                         file_name=name,
#                         mime="text/csv",
#                         use_container_width=True,
#                         key=f"dl_{name}",
#                     )


# # ============================================================
# # MAIN APP
# # ============================================================

# def _get_theme_from_query() -> Optional[str]:
#     params = st.experimental_get_query_params()
#     q_theme = params.get("theme", [None])[0]
#     if q_theme in ("dark", "light"):
#         return q_theme
#     return None


# def main() -> None:
#     st.set_page_config(page_title=APP_TITLE, page_icon="📊", layout="wide", initial_sidebar_state="expanded")

#     if "theme" not in st.session_state:
#         st.session_state["theme"] = "dark"
#     if "question" not in st.session_state:
#         st.session_state["question"] = ""

#     q_theme = _get_theme_from_query()
#     if q_theme and q_theme != st.session_state["theme"]:
#         st.session_state["theme"] = q_theme

#     theme = st.session_state["theme"]
#     inject_css(theme)
#     sync_sidebar_width()

#     render_nav(theme)
#     render_sidebar()
#     render_hero()

#     uploaded = render_upload_zone()

#     if uploaded is None:
#         render_welcome_state()
#         return

#     if uploaded.size > MAX_FILE_SIZE_MB * 1024 * 1024:
#         st.error(f"File too large. Max size is {MAX_FILE_SIZE_MB} MB.")
#         return

#     try:
#         data_bytes = uploaded.getvalue()
#         df, meta = load_dataset(data_bytes, uploaded.name)
#     except Exception as exc:
#         st.error(f"Failed to read CSV: {exc}")
#         return

#     missing = [c for c in REQUIRED_MIN_COLUMNS if c not in df.columns]
#     if missing:
#         st.error(f"Missing required columns: {missing}. Please include date and revenue fields.")
#         return

#     date_min = pd.to_datetime(df["date"], errors="coerce").min() if "date" in df.columns else None
#     date_max = pd.to_datetime(df["date"], errors="coerce").max() if "date" in df.columns else None

#     ai_status = f"🤖 Gemini enabled ({_gemini_model_name})" if _gemini_model else "⚡ Deterministic mode"
#     st.caption(
#         f"Rows: {len(df):,}  |  Columns: {len(df.columns)}  |  Frequency: {meta.get('frequency','N/A')}  |  {ai_status}"
#     )

#     if date_min is not None and date_max is not None and not pd.isna(date_min) and not pd.isna(date_max):
#         dcol1, dcol2 = st.columns([1, 1])
#         with dcol1:
#             start_date = st.date_input("Start date", value=date_min.date(), min_value=date_min.date(), max_value=date_max.date())
#         with dcol2:
#             end_date = st.date_input("End date", value=date_max.date(), min_value=date_min.date(), max_value=date_max.date())

#         filtered_df = df[(df["date"] >= pd.Timestamp(start_date)) & (df["date"] <= pd.Timestamp(end_date))].copy()
#     else:
#         filtered_df = df.copy()

#     render_kpis(filtered_df, theme)

#     with st.expander("Dataset preview (first 10 rows)", expanded=False):
#         st.dataframe(filtered_df.head(10), use_container_width=True)

#     st.markdown('<div class="query-section-title">Ask a question</div>', unsafe_allow_html=True)
#     quick_q = render_quick_chips(filtered_df)

#     question = st.text_input(
#         "",
#         value=quick_q,
#         placeholder="Ask anything... e.g. Which region led Q2 revenue?",
#         label_visibility="collapsed",
#         key="question_input",
#     )

#     if question:
#         st.session_state["question"] = question
#         start = time.perf_counter()
#         result = parse_query(filtered_df, question)
#         elapsed_ms = (time.perf_counter() - start) * 1000

#         render_answer(result, elapsed_ms)

#         assumptions = result.get("assumptions", []) or []
#         if assumptions:
#             st.caption("Assumptions: " + " | ".join(str(x) for x in assumptions))

#         action_plan = result.get("action_plan")
#         if action_plan:
#             with st.expander("Interpreted action plan", expanded=False):
#                 st.json(action_plan)

#         fig = result.get("chart")
#         if fig is not None:
#             st.markdown('<div class="chart-shell">', unsafe_allow_html=True)
#             st.plotly_chart(style_figure(fig, theme), use_container_width=True)
#             st.markdown("</div>", unsafe_allow_html=True)

#         table = result.get("table")
#         if isinstance(table, pd.DataFrame) and not table.empty:
#             st.dataframe(table.head(100), use_container_width=True)

#         dl1, dl2, dl3 = st.columns(3)
#         with dl1:
#             if isinstance(table, pd.DataFrame) and not table.empty:
#                 st.download_button(
#                     "Download Result CSV",
#                     data=table.to_csv(index=False).encode("utf-8"),
#                     file_name="hoplytics_result.csv",
#                     mime="text/csv",
#                     use_container_width=True,
#                 )
#         with dl2:
#             if fig is not None:
#                 try:
#                     png_bytes = fig.to_image(format="png", width=1280, height=720, scale=2)
#                     st.download_button(
#                         "Download Chart PNG",
#                         data=png_bytes,
#                         file_name="hoplytics_chart.png",
#                         mime="image/png",
#                         use_container_width=True,
#                     )
#                 except Exception:
#                     st.caption("PNG export needs `kaleido` package.")
#         with dl3:
#             insight_txt = (
#                 f"INSIGHT\n{result.get('answer','')}\n\n"
#                 f"EXPLANATION\n{result.get('explanation','')}\n\n"
#                 f"ASSUMPTIONS\n" + ("\n".join(str(x) for x in assumptions) if assumptions else "None")
#             )
#             st.download_button(
#                 "Export Insight TXT",
#                 data=insight_txt.encode("utf-8"),
#                 file_name="hoplytics_insight.txt",
#                 mime="text/plain",
#                 use_container_width=True,
#             )

#     st.markdown('<div class="query-section-title">Executive Briefing</div>', unsafe_allow_html=True)
#     render_exec_briefing(filtered_df)

#     st.markdown('<div class="query-section-title">Risk Radar</div>', unsafe_allow_html=True)
#     render_risk_radar(filtered_df)

#     st.markdown('<div class="query-section-title">Forecast</div>', unsafe_allow_html=True)
#     render_forecast(filtered_df, theme)


# if __name__ == "__main__":
#     main()



"""
Hoplytics – Conversational Data Intelligence
Premium Streamlit UI with deterministic analytics + optional Gemini AI.

Run locally:
    streamlit run app.py
"""

from __future__ import annotations

import io
import json
import os
import re
import time
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from sklearn.linear_model import LinearRegression


# ============================================================
# CONFIG / CONSTANTS
# ============================================================

APP_TITLE = "Hoplytics – Conversational Data Intelligence"
APP_SUBTITLE = "Ask questions. Get answers. See charts."
MAX_FILE_SIZE_MB = 15

REQUIRED_MIN_COLUMNS = ["date", "revenue"]

COLUMN_ALIASES = {
    "date": ["date", "transaction_date", "day", "time", "timestamp", "booking_date"],
    "region": ["region", "area", "territory", "zone"],
    "city": ["city", "location", "destination", "place"],
    "property_name": ["property_name", "property", "hotel", "hotel_name"],
    "business_unit": ["business_unit", "unit", "department", "division", "bu"],
    "product_line": ["product_line", "product", "category", "product_category"],
    "revenue": ["revenue", "sales", "income", "total_revenue", "gross_revenue"],
    "operational_cost": ["operational_cost", "cost", "expense", "operating_cost", "opex"],
    "profit": ["profit", "net_profit", "net_income", "earnings"],
    "customer_satisfaction": ["customer_satisfaction", "csat", "satisfaction", "satisfaction_score"],
    "marketing_spend": ["marketing_spend", "marketing", "ad_spend", "marketing_cost"],
    "employee_count": ["employee_count", "employees", "headcount", "staff"],
    "supply_delay_risk": ["supply_delay_risk", "risk", "delay_risk", "supply_risk"],
    "inventory_level": ["inventory_level", "inventory", "stock", "stock_level"],
    "demand_forecast": ["demand_forecast", "forecast", "projected_demand", "demand"],
    "occupancy_rate": ["occupancy_rate", "occupancy", "occupancy_pct"],
    "adr": ["adr", "average_daily_rate", "avg_daily_rate"],
    "revpar": ["revpar", "revenue_per_available_room", "rev_par"],
    "booking_channel": ["booking_channel", "channel", "source", "booking_source"],
    "cancellation_rate": ["cancellation_rate", "cancellation", "cancellations"],
    "food_beverage_revenue": ["food_beverage_revenue", "f&b_revenue", "fnb_revenue", "fb_revenue"],
}

PALETTES = {
    "dark": {
        "bg": "#080C14",
        "surface": "#0F1520",
        "surface2": "#141B28",
        "border": "#1E2D40",
        "border_bright": "#2A3F58",
        "text_primary": "#F0F4FC",
        "text_secondary": "#8899B4",
        "text_muted": "#3D5070",
        "chart_grid": "rgba(255,255,255,0.04)",
        "nav_overlay": "rgba(8,12,20,0.80)",
        "glow_primary": "rgba(16,185,129,0.15)",
        "glow_secondary": "rgba(99,102,241,0.12)",
    },
    "light": {
        "bg": "#F5F7FA",
        "surface": "#FFFFFF",
        "surface2": "#F0F3F8",
        "border": "#E2E8F0",
        "border_bright": "#CBD5E1",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "text_muted": "#94A3B8",
        "chart_grid": "rgba(0,0,0,0.04)",
        "nav_overlay": "rgba(245,247,250,0.85)",
        "glow_primary": "rgba(16,185,129,0.10)",
        "glow_secondary": "rgba(99,102,241,0.08)",
    },
}

ACCENT_PRIMARY   = "#10B981"
ACCENT_SECONDARY = "#6366F1"
WARNING_COLOR    = "#F59E0B"
DANGER_COLOR     = "#F43F5E"
ACCENT_CYAN      = "#06B6D4"

# ============================================================
# OPTIONAL GEMINI SETUP
# ============================================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
_gemini_model = None
_gemini_model_name = None
_gemini_boot_error = None
if GEMINI_API_KEY:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        preferred_models = [
            "models/gemini-2.5-flash",
            "models/gemini-2.0-flash",
            "models/gemini-flash-latest",
            "models/gemini-pro-latest",
        ]
        available = set()
        chosen = None
        try:
            available = {
                m.name
                for m in genai.list_models()
                if "generateContent" in (getattr(m, "supported_generation_methods", []) or [])
            }
            chosen = next((m for m in preferred_models if m in available), None)
            if chosen is None and available:
                chosen = sorted(available)[0]
        except Exception as exc:
            _gemini_boot_error = f"Gemini model discovery failed: {exc}. Trying direct model initialization."

        model_candidates = [chosen] if chosen else []
        model_candidates.extend([m for m in preferred_models if m and m not in model_candidates])
        last_init_err = None
        for cand in model_candidates:
            try:
                _gemini_model = genai.GenerativeModel(cand)
                _gemini_model_name = cand
                _gemini_boot_error = None
                break
            except Exception as exc:
                last_init_err = exc

        if _gemini_model is None and _gemini_boot_error is None:
            _gemini_boot_error = f"Gemini initialization failed: {last_init_err}" if last_init_err else "Gemini initialization failed."
    except Exception as exc:
        _gemini_model = None
        _gemini_model_name = None
        _gemini_boot_error = f"Gemini import/config failed: {exc}"
else:
    _gemini_boot_error = "GEMINI_API_KEY not set."


# ============================================================
# CORE DATA HELPERS (TEST-COMPATIBLE)
# ============================================================

def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _dedupe_columns(df: pd.DataFrame) -> pd.DataFrame:
    if not df.columns.duplicated().any():
        return df
    merged = pd.DataFrame(index=df.index)
    for col in pd.unique(df.columns):
        cols = df.loc[:, df.columns == col]
        if cols.shape[1] == 1:
            merged[col] = cols.iloc[:, 0]
        else:
            base = cols.iloc[:, 0].copy()
            for i in range(1, cols.shape[1]):
                base = base.combine_first(cols.iloc[:, i])
            merged[col] = base
    return merged


def normalize_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str]]:
    mapping: Dict[str, str] = {}
    lookup = {_slug(c): c for c in df.columns}
    for standard_col, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            key = _slug(alias)
            if key in lookup:
                original = lookup[key]
                mapping[original] = standard_col
                break
    normalized = df.rename(columns=mapping)
    normalized = _dedupe_columns(normalized)
    return normalized, mapping


def _to_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series
    cleaned = (
        series.astype(str)
        .str.replace(r"[₹$,]", "", regex=True)
        .str.replace(r"\s+", "", regex=True)
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _infer_frequency(date_series: pd.Series) -> str:
    ds = pd.to_datetime(date_series, errors="coerce").dropna().sort_values().drop_duplicates()
    if len(ds) < 3:
        return "M"
    diffs = ds.diff().dropna().dt.days
    median_gap = float(diffs.median()) if not diffs.empty else 30.0
    return "D" if median_gap <= 2 else "M"


def compute_profit(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    assumptions: List[str] = []
    if "revenue" in df.columns:
        df["revenue"] = _to_numeric(df["revenue"])
    if "operational_cost" in df.columns:
        df["operational_cost"] = _to_numeric(df["operational_cost"])
    if "profit" in df.columns:
        df["profit"] = _to_numeric(df["profit"])
    if "profit" not in df.columns and {"revenue", "operational_cost"}.issubset(df.columns):
        df["profit"] = df["revenue"] - df["operational_cost"]
        assumptions.append("Computed `profit = revenue - operational_cost` because profit column was missing.")
    elif {"profit", "revenue", "operational_cost"}.issubset(df.columns):
        expected = df["revenue"] - df["operational_cost"]
        mismatch = (df["profit"] - expected).abs().fillna(0)
        if (mismatch > 1.0).any():
            assumptions.append("Profit values differed from `revenue - operational_cost` for some rows.")
    return df, assumptions


def _apply_filters(df: pd.DataFrame, filters: Optional[Dict[str, Any]]) -> pd.DataFrame:
    if not filters:
        return df
    out = df.copy()
    for col, rule in filters.items():
        if col not in out.columns:
            continue
        if isinstance(rule, dict) and "start" in rule and "end" in rule:
            out = out[(out[col] >= rule["start"]) & (out[col] <= rule["end"])]
        elif isinstance(rule, tuple) and len(rule) == 2:
            op, val = rule
            if op == "<":   out = out[out[col] < val]
            elif op == "<=": out = out[out[col] <= val]
            elif op == ">":  out = out[out[col] > val]
            elif op == ">=": out = out[out[col] >= val]
        else:
            out = out[out[col] == rule]
    return out


def analyze_top_by(df, metric, by, n=1, filters=None):
    temp = _apply_filters(df, filters)
    if metric not in temp.columns:
        return pd.Series(dtype=float), f"Metric '{metric}' is missing."
    if by not in temp.columns:
        return pd.Series(dtype=float), f"Grouping column '{by}' is missing."
    grouped = temp.groupby(by, dropna=False)[metric].sum().sort_values(ascending=False).head(n)
    expl = f"I grouped {metric} by {by} and summed values"
    if filters:
        expl += " after applying filters"
    return grouped, expl


def trend_analysis(df, metric, period="ME"):
    if "date" not in df.columns:
        return None, "Date column not found."
    if metric not in df.columns:
        return None, f"Metric '{metric}' not found."
    temp = df[["date", metric]].copy().dropna()
    temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
    temp = temp.dropna(subset=["date"])
    if temp.empty:
        return None, "No valid date rows available."
    ts = temp.groupby("date", as_index=False)[metric].sum().sort_values("date")
    ts = ts.set_index("date").resample(period).sum().reset_index()
    return ts, f"I aggregated {metric} over time at {period} frequency."


def compare_groups(df, metric, by):
    if metric not in df.columns:
        return None, f"Metric '{metric}' not found."
    if by not in df.columns:
        return None, f"Grouping column '{by}' not found."
    grouped = df.groupby(by, dropna=False)[metric].sum().sort_values(ascending=False)
    avg = grouped.mean()
    pct_vs_avg = ((grouped - avg) / avg * 100).replace([np.inf, -np.inf], 0).fillna(0)
    result = pd.DataFrame({metric: grouped, "pct_vs_avg": pct_vs_avg.round(2)})
    return result, f"I compared {metric} by {by} and computed % difference vs group average."


def anomaly_check(df, metric):
    if metric not in df.columns:
        return pd.DataFrame(), f"Metric '{metric}' not found."
    series = _to_numeric(df[metric]).dropna()
    if series.empty:
        return pd.DataFrame(), f"No numeric values available for '{metric}'."
    q1, q3 = series.quantile(0.25), series.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    anomalies = df[(df[metric] < lower) | (df[metric] > upper)].copy()
    return anomalies, f"IQR bounds for {metric}: [{lower:,.2f}, {upper:,.2f}]"


def detect_anomalies(df, metrics=("revenue", "profit")):
    output: Dict[str, Tuple[pd.DataFrame, int]] = {}
    for m in metrics:
        if m in df.columns:
            anomalous, _ = anomaly_check(df, m)
            output[m] = (anomalous, len(anomalous))
    return output


def generate_executive_summary(df):
    insights: List[str] = []
    assumptions: List[str] = []
    if "revenue" in df.columns:
        total_revenue = float(df["revenue"].sum())
        insights.append(f"Total recorded revenue is {total_revenue:,.0f} across {len(df):,} records.")
    by_col = next((c for c in ["city", "region", "business_unit", "property_name", "product_line"] if c in df.columns), None)
    if by_col and "revenue" in df.columns:
        top = df.groupby(by_col)["revenue"].sum().sort_values(ascending=False)
        insights.append(f"Top {by_col.replace('_', ' ')} by revenue is {top.index[0]} at {top.iloc[0]:,.0f}.")
    if "profit" in df.columns:
        total_profit = float(df["profit"].sum())
        margin = (total_profit / df["revenue"].sum() * 100) if df["revenue"].sum() else 0
        insights.append(f"Aggregate profit is {total_profit:,.0f} with an overall margin of {margin:.1f}%.")
    if "customer_satisfaction" in df.columns:
        csat = float(df["customer_satisfaction"].mean())
        insights.append(f"Average customer satisfaction is {csat:.2f}/10 based on available records.")
    if "supply_delay_risk" in df.columns:
        high = int((df["supply_delay_risk"].astype(str).str.lower() == "high").sum())
        insights.append(f"High supply-delay risk appears in {high} records and should be monitored weekly.")
    if "date" in df.columns and "revenue" in df.columns:
        monthly = df.groupby(pd.Grouper(key="date", freq="ME"))["revenue"].sum().dropna()
        if len(monthly) >= 2:
            growth = (monthly.iloc[-1] - monthly.iloc[0]) / monthly.iloc[0] * 100 if monthly.iloc[0] else 0
            direction = "increased" if growth >= 0 else "decreased"
            insights.append(f"Revenue has {direction} by {abs(growth):.1f}% from first to last observed month.")
    if not insights:
        insights.append("Dataset loaded, but not enough required metrics were found for executive insight generation.")
        assumptions.append("Provide at least revenue/date columns for stronger insight quality.")
    return insights, assumptions


def forecast_revenue(df, periods_ahead=1):
    if "date" not in df.columns or "revenue" not in df.columns:
        return None, None, None
    temp = df[["date", "revenue"]].copy().dropna()
    temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
    temp = temp.dropna(subset=["date"]).sort_values("date")
    if temp.empty:
        return None, None, None
    freq = _infer_frequency(temp["date"])
    ts = temp.groupby("date", as_index=False)["revenue"].sum().sort_values("date")
    if len(ts) < 3:
        return None, ts, freq
    ts["t"] = np.arange(len(ts))
    X = ts[["t"]].values
    y = ts["revenue"].values
    model = LinearRegression()
    model.fit(X, y)
    r2 = float(np.clip(model.score(X, y), 0.0, 1.0))
    future_t = np.arange(len(ts), len(ts) + periods_ahead).reshape(-1, 1)
    preds = model.predict(future_t)
    residuals = y - model.predict(X)
    resid_std = float(np.std(residuals)) if len(residuals) > 1 else 0.0
    last_date = ts["date"].max()
    delta = timedelta(days=1 if freq == "D" else 30)
    future_dates = [last_date + delta * i for i in range(1, periods_ahead + 1)]
    forecast_df = pd.DataFrame({
        "date": future_dates,
        "prediction": preds,
        "upper": preds + 1.96 * resid_std,
        "lower": preds - 1.96 * resid_std,
    })
    result = {
        "prediction": float(preds[0]),
        "next_date": future_dates[0],
        "confidence": r2,
        "upper": float(forecast_df["upper"].iloc[0]),
        "lower": float(forecast_df["lower"].iloc[0]),
        "trend": "growing" if model.coef_[0] >= 0 else "declining",
        "slope": float(model.coef_[0]),
        "forecast_df": forecast_df,
    }
    return result, ts[["date", "revenue"]], freq


# ============================================================
# QUERY LAYER
# ============================================================

def _sanitize_text(text: str) -> str:
    return re.sub(r"[^\w\s<>=\-.,?%]", " ", str(text)).strip()


def _pick_metric(q, df):
    candidates = [
        ("profit", ["profit", "margin"]),
        ("customer_satisfaction", ["csat", "satisfaction", "experience"]),
        ("occupancy_rate", ["occupancy"]),
        ("adr", ["adr", "average daily rate"]),
        ("revpar", ["revpar"]),
        ("marketing_spend", ["marketing", "ad spend"]),
        ("inventory_level", ["inventory"]),
        ("revenue", ["revenue", "sales", "income"]),
    ]
    for metric, words in candidates:
        if metric in df.columns and any(w in q for w in words):
            return metric
    return "revenue" if "revenue" in df.columns else next(
        (c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])), "revenue"
    )


def _pick_group_column(q, df):
    if "city" in q and "city" in df.columns: return "city"
    if "region" in q and "region" in df.columns: return "region"
    if ("business" in q or "unit" in q) and "business_unit" in df.columns: return "business_unit"
    if "product" in q and "product_line" in df.columns: return "product_line"
    if ("property" in q or "hotel" in q) and "property_name" in df.columns: return "property_name"
    if "channel" in q and "booking_channel" in df.columns: return "booking_channel"
    fallback = ["region", "city", "business_unit", "product_line", "property_name"]
    return next((c for c in fallback if c in df.columns), df.columns[0])


def _extract_time_filter(q, df):
    assumptions: List[str] = []
    if "date" not in df.columns:
        return None, assumptions
    date_min = pd.to_datetime(df["date"], errors="coerce").min()
    date_max = pd.to_datetime(df["date"], errors="coerce").max()
    if pd.isna(date_min) or pd.isna(date_max):
        return None, assumptions
    quarter_map = {"q1": (1, 3), "q2": (4, 6), "q3": (7, 9), "q4": (10, 12)}
    for qtr, (start_m, end_m) in quarter_map.items():
        if qtr in q:
            year = int(date_max.year)
            start = pd.Timestamp(year=year, month=start_m, day=1)
            end = (pd.Timestamp(year=year, month=end_m, day=1) + pd.offsets.MonthEnd(0))
            assumptions.append(f"Interpreted {qtr.upper()} as {start.date()} to {end.date()}.")
            return {"date": {"start": start, "end": end}}, assumptions
    if "last 12 months" in q:
        end = date_max
        start = end - pd.DateOffset(months=12)
        assumptions.append(f"Used rolling last 12 months: {start.date()} to {end.date()}.")
        return {"date": {"start": start, "end": end}}, assumptions
    return None, assumptions


def _extract_numeric_filter(q, df):
    filters: Dict[str, Tuple[str, float]] = {}
    pattern = r"(inventory|inventory_level|revenue|profit|occupancy|occupancy_rate)\s*(<=|>=|<|>)\s*(\d+(?:\.\d+)?)"
    matches = re.findall(pattern, q)
    for metric_raw, op, val in matches:
        val_num = float(val)
        if metric_raw in ("inventory", "inventory_level") and "inventory_level" in df.columns:
            filters["inventory_level"] = (op, val_num)
        elif metric_raw in ("occupancy", "occupancy_rate") and "occupancy_rate" in df.columns:
            filters["occupancy_rate"] = (op, val_num)
        elif metric_raw in ("revenue", "profit") and metric_raw in df.columns:
            filters[metric_raw] = (op, val_num)
    return filters


def _generate_action_plan_with_llm(question, df):
    if _gemini_model is None:
        return None, "Gemini API key is not configured."
    schema = {
        "intent": "top|trend|compare|filter",
        "metric": "column name",
        "group_by": "column name",
        "sort": "desc|asc",
        "limit": 1,
        "filters": {},
        "time_filter": {"quarter": "Q1/Q2/Q3/Q4 or null", "last_months": "int or null"},
    }
    prompt = f"""You are a strict analytics planner. Output ONLY valid JSON (no markdown) with this schema:
{json.dumps(schema)}
Question: {question}
Available columns: {', '.join(df.columns)}"""
    try:
        try:
            response = _gemini_model.generate_content(
                prompt,
                generation_config={"temperature": 0.0, "top_p": 0.1, "max_output_tokens": 280},
            )
        except TypeError:
            response = _gemini_model.generate_content(prompt)

        raw = (getattr(response, "text", None) or "").strip()
        if not raw and getattr(response, "candidates", None):
            parts = []
            for c in response.candidates:
                for p in getattr(getattr(c, "content", None), "parts", []) or []:
                    txt = getattr(p, "text", None)
                    if txt:
                        parts.append(txt)
            raw = "\n".join(parts).strip()
        start = raw.find("{")
        end = raw.rfind("}")
        if start == -1 or end == -1:
            return None, f"LLM response did not contain JSON: {raw[:160]}"
        obj = json.loads(raw[start: end + 1])
        return obj, None
    except Exception as exc:
        return None, f"LLM planning failed: {exc}"


def _validate_action_plan(plan, df):
    assumptions: List[str] = []
    out = dict(plan)
    metric = out.get("metric")
    if metric not in df.columns:
        inferred = _pick_metric(json.dumps(plan).lower(), df)
        out["metric"] = inferred
        assumptions.append(f"LLM metric '{metric}' not found; used '{inferred}'.")
    group_by = out.get("group_by")
    if group_by not in df.columns:
        inferred_by = _pick_group_column(json.dumps(plan).lower(), df)
        out["group_by"] = inferred_by
        assumptions.append(f"LLM group_by '{group_by}' not found; used '{inferred_by}'.")
    intent = str(out.get("intent", "")).lower()
    if intent not in {"top", "trend", "compare", "filter"}:
        out["intent"] = "top"
        assumptions.append("LLM intent invalid; defaulted to 'top'.")
    try:
        out["limit"] = max(1, int(out.get("limit", 1)))
    except Exception:
        out["limit"] = 1
    return out, assumptions


def _execute_action_plan(df, plan):
    intent = plan.get("intent", "top")
    metric = plan.get("metric", "revenue")
    group_by = plan.get("group_by", "region")
    limit = int(plan.get("limit", 1))
    if intent == "trend":
        ts, expl = trend_analysis(df, metric, period="ME")
        if ts is None:
            return {"answer": "Unable to run trend analysis.", "chart": None, "explanation": expl, "assumptions": [], "table": None}
        fig = px.line(ts, x="date", y=metric)
        return {"answer": f"TL;DR: {metric.replace('_',' ').title()} trend over {len(ts)} periods.", "chart": fig, "explanation": expl, "assumptions": [], "table": ts}
    if intent == "compare":
        comp, expl = compare_groups(df, metric, group_by)
        if comp is None or comp.empty:
            return {"answer": "Unable to compare groups.", "chart": None, "explanation": expl, "assumptions": [], "table": None}
        fig = px.bar(comp.reset_index(), x=group_by, y=metric)
        return {"answer": f"TL;DR: Compared {metric.replace('_',' ')} across {group_by.replace('_',' ')}.", "chart": fig, "explanation": expl, "assumptions": [], "table": comp.reset_index()}
    top, expl = analyze_top_by(df, metric=metric, by=group_by, n=limit)
    if top.empty:
        return {"answer": "Unable to compute top result.", "chart": None, "explanation": expl, "assumptions": [], "table": None}
    winner = top.index[0]
    value = top.iloc[0]
    fig = px.bar(top.reset_index(), x=group_by, y=metric)
    return {"answer": f"TL;DR: {winner} leads {metric.replace('_',' ')} at {value:,.0f}.", "chart": fig, "explanation": expl, "assumptions": [], "table": top.reset_index()}


def parse_deterministic_query(df, question):
    q = _sanitize_text(question).lower()
    assumptions: List[str] = []
    time_filter, time_assumptions = _extract_time_filter(q, df)
    assumptions.extend(time_assumptions)
    metric = _pick_metric(q, df)
    group_col = _pick_group_column(q, df)

    if "high risk" in q or ("supply" in q and "risk" in q):
        if "supply_delay_risk" not in df.columns:
            return {"answer": "TL;DR: Supply delay risk column missing.", "chart": None, "explanation": "supply_delay_risk not found.", "assumptions": assumptions, "table": None}
        filtered = df[df["supply_delay_risk"].astype(str).str.lower() == "high"].copy()
        assumptions.append("Interpreted as supply_delay_risk = High.")
        numeric_filters = _extract_numeric_filter(q, df)
        for col, rule in numeric_filters.items():
            filtered = _apply_filters(filtered, {col: rule})
            assumptions.append(f"Applied numeric filter {col} {rule[0]} {rule[1]:g}.")
        display_cols = [c for c in ["date", "region", "city", "business_unit", "product_line", "inventory_level", "revenue", "profit"] if c in filtered.columns]
        table = filtered[display_cols].copy() if display_cols else filtered.copy()
        answer = f"TL;DR: Found {len(table)} high-risk records." if not table.empty else "TL;DR: No records match the high-risk filter."
        fig = None
        if not table.empty:
            by = group_col if group_col in table.columns else (display_cols[1] if len(display_cols) > 1 else None)
            if by and "revenue" in table.columns:
                agg = table.groupby(by, as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
                fig = px.bar(agg, x=by, y="revenue", color_discrete_sequence=[DANGER_COLOR])
        return {"answer": answer, "chart": fig, "explanation": "Filtered by supply_delay_risk = High.", "assumptions": assumptions, "table": table}

    if any(t in q for t in ["trend", "over time", "monthly", "timeline", "last 12 months"]):
        ts, expl = trend_analysis(_apply_filters(df, time_filter), metric, period="ME")
        if ts is None:
            return {"answer": "TL;DR: Unable to compute trend — missing columns.", "chart": None, "explanation": expl, "assumptions": assumptions, "table": None}
        rolling_std = ts[metric].rolling(3, min_periods=1).std().fillna(0)
        ts["upper"] = ts[metric] + rolling_std
        ts["lower"] = ts[metric] - rolling_std
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=ts["date"], y=ts["upper"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=ts["date"], y=ts["lower"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(16,185,129,0.12)", name="Band", showlegend=False))
        fig.add_trace(go.Scatter(x=ts["date"], y=ts[metric], mode="lines+markers", name=metric.replace("_"," ").title(), line=dict(color=ACCENT_PRIMARY, width=3), marker=dict(size=5, color=ACCENT_PRIMARY)))
        answer = f"TL;DR: {metric.replace('_',' ').title()} trend over {len(ts)} periods."
        return {"answer": answer, "chart": fig, "explanation": expl, "assumptions": assumptions, "table": ts}

    if any(t in q for t in ["compare", "versus", "vs", "breakdown"]):
        comp, expl = compare_groups(_apply_filters(df, time_filter), metric, group_col)
        if comp is None or comp.empty:
            return {"answer": "TL;DR: Could not compare groups.", "chart": None, "explanation": expl, "assumptions": assumptions, "table": None}
        comp_reset = comp.reset_index()
        fig = px.bar(comp_reset, x=group_col, y=metric, color="pct_vs_avg", color_continuous_scale=[[0, DANGER_COLOR], [0.5, WARNING_COLOR], [1, ACCENT_PRIMARY]])
        answer = f"TL;DR: Compared {metric.replace('_',' ')} by {group_col.replace('_',' ')}."
        return {"answer": answer, "chart": fig, "explanation": expl, "assumptions": assumptions, "table": comp_reset}

    top_words = ["highest", "top", "best", "most", "maximum", "lowest", "least", "worst"]
    if any(t in q for t in top_words):
        ascending = any(t in q for t in ["lowest", "least", "worst", "minimum"])
        ranked, expl = analyze_top_by(_apply_filters(df, time_filter), metric, group_col, n=10)
        if ranked.empty:
            return {"answer": "TL;DR: Could not compute ranking.", "chart": None, "explanation": expl, "assumptions": assumptions, "table": None}
        ranked = ranked.sort_values(ascending=ascending)
        pick_name = ranked.index[0]
        pick_value = ranked.iloc[0]
        descriptor = "lowest" if ascending else "highest"
        ans = f"TL;DR: {pick_name} has the {descriptor} {metric.replace('_',' ')} at {pick_value:,.0f}."
        rank_df = ranked.reset_index()
        colors = [ACCENT_PRIMARY if i == 0 else PALETTES["dark"]["border_bright"] for i in range(len(rank_df))]
        fig = px.bar(rank_df.head(8), x=group_col, y=metric, color_discrete_sequence=[ACCENT_PRIMARY])
        return {"answer": ans, "chart": fig, "explanation": expl, "assumptions": assumptions, "table": rank_df}

    return {
        "answer": "TL;DR: I could not parse that query. Try: top/trend/compare/risk queries.",
        "chart": None,
        "explanation": "No deterministic pattern matched.",
        "assumptions": assumptions,
        "table": None,
    }


def parse_query(df, question, mode="auto"):
    safe_question = _sanitize_text(question)
    llm_assumptions: List[str] = []
    llm_error = None

    use_llm = mode in {"auto", "gemini"}
    if use_llm and _gemini_model is not None:
        plan, llm_err = _generate_action_plan_with_llm(safe_question, df)
        if plan:
            validated, plan_assumptions = _validate_action_plan(plan, df)
            llm_assumptions.extend(plan_assumptions)
            result = _execute_action_plan(df, validated)
            result["assumptions"] = llm_assumptions + result.get("assumptions", [])
            result["action_plan"] = validated
            result["query_engine"] = "gemini"
            result["query_engine_label"] = f"Gemini · {_gemini_model_name}" if _gemini_model_name else "Gemini"
            result["llm_error"] = None
            return result
        if llm_err:
            llm_assumptions.append(llm_err)
            llm_error = llm_err
    elif use_llm and _gemini_model is None:
        llm_error = _gemini_boot_error or "Gemini not initialized."
        llm_assumptions.append(llm_error)

    if mode == "gemini":
        reason = llm_error or "Gemini did not return a valid action plan."
        return {
            "answer": "TL;DR: Gemini could not answer this query right now.",
            "chart": None,
            "explanation": reason,
            "assumptions": llm_assumptions,
            "table": None,
            "action_plan": {"intent": "gemini_only_failed", "reason": reason},
            "query_engine": "gemini_failed",
            "query_engine_label": "Gemini failed",
            "llm_error": reason,
        }

    deterministic = parse_deterministic_query(df, safe_question)
    deterministic["assumptions"] = llm_assumptions + deterministic.get("assumptions", [])
    deterministic["action_plan"] = {
        "intent": "deterministic_fallback",
        "reason": llm_error if use_llm else "Deterministic mode selected.",
    }
    deterministic["query_engine"] = "deterministic"
    deterministic["query_engine_label"] = "Deterministic"
    deterministic["llm_error"] = llm_error
    return deterministic


# ============================================================
# CACHED LOADING
# ============================================================

@st.cache_data(show_spinner=False)
def load_dataset(file_bytes: bytes, file_name: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    del file_name
    raw_df = pd.read_csv(io.BytesIO(file_bytes))
    raw_rows, raw_cols = raw_df.shape
    df, mapping = normalize_columns(raw_df)
    for num_col in ["revenue", "operational_cost", "profit", "customer_satisfaction",
                    "marketing_spend", "employee_count", "inventory_level", "demand_forecast",
                    "occupancy_rate", "adr", "revpar", "cancellation_rate", "food_beverage_revenue"]:
        if num_col in df.columns:
            df[num_col] = _to_numeric(df[num_col])
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df, profit_assumptions = compute_profit(df)
    df = df.dropna(how="all")
    meta = {
        "shape_before": (raw_rows, raw_cols),
        "shape_after": df.shape,
        "mapping": mapping,
        "assumptions": profit_assumptions,
        "frequency": _infer_frequency(df["date"]) if "date" in df.columns else None,
    }
    return df, meta


# ============================================================
# CSS INJECTION — RICH ANIMATIONS
# ============================================================

def inject_css(theme: str) -> None:
    p = PALETTES[theme]

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {{
      --bg: {p['bg']};
      --surface: {p['surface']};
      --surface2: {p['surface2']};
      --border: {p['border']};
      --border-b: {p['border_bright']};
      --text: {p['text_primary']};
      --text2: {p['text_secondary']};
      --muted: {p['text_muted']};
      --grid: {p['chart_grid']};
      --nav-bg: {p['nav_overlay']};
      --glow1: {p['glow_primary']};
      --glow2: {p['glow_secondary']};
      --em: {ACCENT_PRIMARY};
      --in: {ACCENT_SECONDARY};
      --am: {WARNING_COLOR};
      --ro: {DANGER_COLOR};
      --cy: {ACCENT_CYAN};
      --r-sm: 10px;
      --r-md: 14px;
      --r-pill: 999px;
    }}

    *, *::before, *::after {{ box-sizing: border-box; margin: 0; }}

    html, body, [class*="css"] {{
      font-family: 'Outfit', system-ui, sans-serif;
      color: var(--text);
    }}
    body {{ background: var(--bg); }}
    .stApp {{ background: var(--bg); }}
    .block-container {{ max-width: 1320px; padding-top: 5.5rem; padding-bottom: 3rem; }}
    #MainMenu, footer, header {{ visibility: hidden; }}

    /* ── SIDEBAR ── */
    [data-testid="stSidebar"] {{
      background: var(--surface) !important;
      border-right: 1px solid var(--border) !important;
    }}
    [data-testid="stSidebar"] * {{ color: var(--text) !important; }}
    [data-testid="stSidebar"] .stButton > button {{
      background: var(--surface2) !important;
      border: 1px solid var(--border) !important;
      color: var(--text) !important;
      border-radius: var(--r-pill) !important;
      font-size: 0.82rem !important;
      transition: all 0.22s ease !important;
    }}
    [data-testid="stSidebar"] .stButton > button:hover {{
      border-color: var(--em) !important;
      background: color-mix(in srgb, var(--em) 10%, var(--surface2)) !important;
      transform: translateX(3px);
    }}

    /* ── NAV ── */
    .nav-bar {{
      position: fixed; top: 0; left: 0; right: 0; height: 54px;
      z-index: 1000;
      backdrop-filter: blur(20px) saturate(160%);
      background: var(--nav-bg);
      border-bottom: 1px solid var(--border);
      display: flex; align-items: center; justify-content: space-between;
      padding: 0 1.4rem;
      animation: navDrop 0.5s cubic-bezier(0.22,1,0.36,1) both;
    }}
    @keyframes navDrop {{
      from {{ transform: translateY(-100%); opacity: 0; }}
      to   {{ transform: translateY(0);    opacity: 1; }}
    }}
    .nav-spacer {{
      flex: 1;
      min-width: 100px;
    }}
    .nav-logo {{
      display: flex; align-items: center; gap: 0.6rem;
      font-weight: 700; font-size: 1.18rem; letter-spacing: -0.01em;
      position: absolute; left: 50%; transform: translateX(-50%);
    }}
    .nav-orb {{
      width: 28px; height: 28px; border-radius: 50%;
      background: linear-gradient(135deg, var(--em), var(--in));
      box-shadow: 0 0 16px var(--glow1);
      animation: orbPulse 3s ease-in-out infinite;
      flex-shrink: 0;
    }}
    @keyframes orbPulse {{
      0%,100% {{ box-shadow: 0 0 16px var(--glow1); transform: scale(1); }}
      50%      {{ box-shadow: 0 0 28px var(--glow1), 0 0 8px var(--glow2); transform: scale(1.06); }}
    }}
    .nav-wordmark {{
      background: linear-gradient(135deg, var(--em) 30%, var(--in));
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      white-space: nowrap;
    }}
    .nav-tagline {{ 
      color: var(--text2);
      font-size: 0.78rem;
      font-weight: 400;
      white-space: nowrap;
      margin-left: 0.4rem;
      opacity: 0.8;
    }}
    .nav-right {{ 
      display: flex; align-items: center; gap: 0.6rem;
      flex: 1;
      justify-content: flex-end;
      min-width: 100px;
    }}
    .nav-badge {{
      font-size: 0.73rem; letter-spacing: 0.06em; text-transform: uppercase;
      border: 1px solid var(--border); border-radius: var(--r-pill);
      padding: 0.25rem 0.7rem; color: var(--text2);
      background: var(--surface2);
    }}
    .nav-badge.ai {{
      border-color: color-mix(in srgb, var(--em) 50%, var(--border));
      color: var(--em);
      background: color-mix(in srgb, var(--em) 8%, var(--surface));
      animation: badgeGlow 2s ease-in-out infinite;
    }}
    @keyframes badgeGlow {{
      0%,100% {{ box-shadow: none; }}
      50%      {{ box-shadow: 0 0 12px var(--glow1); }}
    }}

    /* ── HERO ── */
    .hero-section {{
      position: relative; overflow: hidden;
      border: 1px solid var(--border); border-radius: var(--r-md);
      background: var(--surface);
      padding: 2rem 2rem 1.8rem;
      text-align: center;
      margin-bottom: 1.8rem;
      animation: heroReveal 0.8s cubic-bezier(0.22,1,0.36,1) both;
    }}
    @keyframes heroReveal {{
      from {{ opacity: 0; transform: translateY(24px) scale(0.98); }}
      to   {{ opacity: 1; transform: translateY(0)  scale(1); }}
    }}
    .hero-mesh {{
      position: absolute; inset: -40% -20%;
      background:
        radial-gradient(ellipse at 20% 40%, color-mix(in srgb, var(--em) 28%, transparent) 0%, transparent 50%),
        radial-gradient(ellipse at 80% 30%, color-mix(in srgb, var(--in) 30%, transparent) 0%, transparent 52%),
        radial-gradient(ellipse at 55% 90%, color-mix(in srgb, var(--am) 18%, transparent) 0%, transparent 48%);
      animation: meshDrift 14s ease-in-out infinite;
      pointer-events: none; z-index: 0;
    }}
    @keyframes meshDrift {{
      0%,100% {{ transform: translate(0,0) scale(1); }}
      30%     {{ transform: translate(3%,-2%) scale(1.05); }}
      70%     {{ transform: translate(-2%,3%) scale(0.97); }}
    }}
    .hero-particles {{
      position: absolute; inset: 0; pointer-events: none; z-index: 0;
      overflow: hidden;
    }}
    .particle {{
      position: absolute;
      width: 2px; height: 2px;
      border-radius: 50%;
      background: var(--em);
      opacity: 0;
      animation: particleFloat var(--dur, 8s) var(--delay, 0s) ease-in-out infinite;
    }}
    @keyframes particleFloat {{
      0%   {{ opacity: 0; transform: translateY(0) scale(0); }}
      10%  {{ opacity: 0.6; transform: translateY(-10px) scale(1); }}
      90%  {{ opacity: 0.3; }}
      100% {{ opacity: 0; transform: translateY(-120px) scale(0); }}
    }}
    .hero-body {{ position: relative; z-index: 1; }}
    .hero-eyebrow {{
      display: inline-flex; align-items: center; gap: 0.5rem;
      font-size: 0.72rem; letter-spacing: 0.14em; text-transform: uppercase;
      color: var(--em); font-weight: 600;
      border: 1px solid color-mix(in srgb, var(--em) 35%, var(--border));
      border-radius: var(--r-pill); padding: 0.28rem 0.8rem;
      margin-bottom: 0.7rem;
      animation: fadeUp 0.6s 0.1s both;
    }}
    .hero-eyebrow-dot {{
      width: 6px; height: 6px; border-radius: 50%;
      background: var(--em); animation: dotBlink 1.5s ease-in-out infinite;
    }}
    @keyframes dotBlink {{
      0%,100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }}
    }}
    .hero-title {{
      font-size: clamp(2.2rem, 5vw, 3.6rem);
      font-weight: 800; line-height: 1.08;
      letter-spacing: -0.03em;
      background: linear-gradient(140deg, var(--em) 0%, var(--in) 55%, var(--cy) 100%);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      margin-bottom: 0.6rem;
      animation: fadeUp 0.65s 0.2s both;
    }}
    .hero-sub {{
      color: var(--text2); font-size: 0.95rem; font-weight: 400;
      max-width: 420px; margin: 0 auto 1rem;
      line-height: 1.65; animation: fadeUp 0.7s 0.3s both;
    }}
    .hero-chips {{
      display: flex; gap: 0.55rem; justify-content: center; flex-wrap: wrap;
      animation: fadeUp 0.75s 0.4s both;
    }}
    .hero-chip {{
      font-size: 0.76rem; padding: 0.3rem 0.78rem;
      border: 1px solid var(--border); border-radius: var(--r-pill);
      color: var(--text2); background: var(--surface2);
    }}

    /* ── UPLOAD ZONE ── */
    .upload-zone {{
      max-width: 580px; margin: 0 auto 1.8rem;
      border: 2px dashed var(--border-b);
      border-radius: var(--r-md);
      background: var(--surface);
      padding: 1.1rem 1.2rem 1.3rem;
      transition: border-color 0.3s, box-shadow 0.3s, transform 0.3s;
      animation: fadeUp 0.7s 0.5s both;
    }}
    .upload-zone:hover {{
      border-color: var(--em);
      box-shadow: 0 0 32px var(--glow1), 0 0 0 1px color-mix(in srgb, var(--em) 25%, transparent);
      transform: translateY(-2px);
    }}
    .upload-hint {{
      text-align: center; color: var(--text2);
      font-size: 0.9rem; margin-bottom: 0.7rem;
    }}

    /* ── QUERY INPUT ── */
    .query-label {{
      font-size: 0.72rem; letter-spacing: 0.12em; text-transform: uppercase;
      color: var(--text2); font-weight: 600; margin: 1.4rem 0 0.55rem;
    }}
    .query-highlight {{
      display: flex; align-items: center; gap: 0.55rem;
      margin: 0.2rem 0 0.65rem;
      border: 1px solid var(--border);
      background: linear-gradient(90deg, color-mix(in srgb, var(--em) 12%, transparent), var(--surface));
      border-radius: var(--r-pill);
      padding: 0.42rem 0.85rem;
      color: var(--text2);
      font-size: 0.8rem;
      font-weight: 500;
      animation: fadeUp 0.45s ease;
    }}
    .query-highlight-dot {{
      width: 8px; height: 8px; border-radius: 999px;
      background: linear-gradient(135deg, var(--em), var(--in));
      box-shadow: 0 0 0 4px color-mix(in srgb, var(--em) 18%, transparent);
      animation: dotBlink 1.8s ease-in-out infinite;
      flex: 0 0 8px;
    }}
    div[data-testid="stTextInput"] {{
      position: relative;
      margin: 0.15rem 0 0.8rem;
    }}
    div[data-testid="stTextInput"]::before {{
      content: "";
      position: absolute;
      inset: -6px -10px;
      border-radius: 36px;
      background: linear-gradient(120deg, color-mix(in srgb, var(--em) 38%, transparent), color-mix(in srgb, var(--in) 32%, transparent));
      opacity: 0.45;
      filter: blur(12px);
      z-index: 0;
      pointer-events: none;
    }}
    div[data-testid="stTextInput"] > div {{
      position: relative;
      z-index: 1;
    }}
    div[data-testid="stTextInput"] input {{
      height: 62px !important;
      border-radius: var(--r-pill) !important;
      border: 1.6px solid color-mix(in srgb, var(--em) 48%, var(--border-b)) !important;
      background: linear-gradient(180deg, color-mix(in srgb, var(--surface2) 70%, transparent), var(--surface)) !important;
      color: var(--text) !important;
      font-size: 1.14rem !important;
      font-weight: 500 !important;
      font-family: 'Outfit', sans-serif !important;
      padding: 0 1.45rem !important;
      transition: all 0.25s ease !important;
      box-shadow: 0 8px 24px color-mix(in srgb, var(--bg) 55%, transparent), inset 0 1px 0 color-mix(in srgb, var(--surface2) 75%, transparent) !important;
    }}
    div[data-testid="stTextInput"] input:hover {{
      border-color: color-mix(in srgb, var(--em) 72%, var(--border-b)) !important;
    }}
    div[data-testid="stTextInput"] input:focus {{
      border-color: var(--em) !important;
      box-shadow: 0 0 0 4px color-mix(in srgb, var(--em) 26%, transparent), 0 0 28px var(--glow1), 0 12px 30px color-mix(in srgb, var(--em) 18%, transparent) !important;
      outline: none !important;
      transform: translateY(-1px);
    }}
    div[data-testid="stTextInput"] input::placeholder {{
      color: color-mix(in srgb, var(--text2) 70%, var(--muted)) !important;
      opacity: 1 !important;
    }}

    /* ── VOICE CONTROLS ── */
    .voice-wrap {{
      border: 1px solid var(--border);
      border-radius: var(--r-pill);
      background: linear-gradient(120deg, color-mix(in srgb, var(--in) 8%, transparent), var(--surface));
      padding: 0.34rem 0.55rem;
      margin: 0.15rem 0 0.7rem;
      animation: fadeUp 0.5s ease;
    }}
    .voice-row {{
      display: flex;
      align-items: center;
      gap: 0.55rem;
      justify-content: space-between;
      flex-wrap: wrap;
    }}
    .voice-btn {{
      border: 1px solid var(--border-b);
      border-radius: var(--r-pill);
      background: var(--surface2);
      color: var(--text);
      font-family: 'Outfit', sans-serif;
      font-weight: 600;
      font-size: 0.82rem;
      padding: 0.32rem 0.72rem;
      cursor: pointer;
      transition: all 0.25s ease;
    }}
    .voice-btn:hover {{
      border-color: var(--em);
      box-shadow: 0 0 0 2px var(--glow1);
      transform: translateY(-1px);
    }}
    .voice-btn.listening {{
      background: color-mix(in srgb, var(--ro) 16%, var(--surface2));
      border-color: var(--ro);
      color: var(--text);
      animation: pulseMic 1.2s ease-in-out infinite;
    }}
    .voice-meta {{
      display: flex;
      align-items: center;
      gap: 0.45rem;
      color: var(--text2);
      font-size: 0.78rem;
    }}
    .voice-dot {{
      width: 7px;
      height: 7px;
      border-radius: 999px;
      background: var(--em);
      box-shadow: 0 0 0 3px color-mix(in srgb, var(--em) 18%, transparent);
    }}
    .voice-hint {{
      font-size: 0.74rem;
      color: var(--muted);
      margin-left: auto;
    }}
    @keyframes pulseMic {{
      0%,100% {{ transform: scale(1); box-shadow: 0 0 0 0 rgba(244,63,94,0.25); }}
      50% {{ transform: scale(1.03); box-shadow: 0 0 0 7px rgba(244,63,94,0.06); }}
    }}

    /* ── CHIPS ── */
    .stButton > button {{
      border-radius: var(--r-pill) !important;
      border: 1px solid var(--border) !important;
      background: var(--surface) !important;
      color: var(--text2) !important;
      font-family: 'Outfit', sans-serif !important;
      font-size: 0.82rem !important;
      transition: all 0.2s ease !important;
    }}
    .stButton > button:hover {{
      border-color: var(--em) !important;
      background: color-mix(in srgb, var(--em) 8%, var(--surface)) !important;
      color: var(--text) !important;
      transform: translateY(-2px) !important;
      box-shadow: 0 4px 16px var(--glow1) !important;
    }}
    .stButton > button:active {{ transform: translateY(0) !important; }}

    /* ── FILE UPLOADER ── */
    section[data-testid="stFileUploader"] {{
      background: transparent !important;
    }}
    section[data-testid="stFileUploader"] > div {{
      background: var(--surface) !important;
      border: none !important;
    }}
    section[data-testid="stFileUploader"] > div > div {{
      background: var(--surface) !important;
      border: 1px solid var(--border) !important;
      border-radius: var(--r-sm) !important;
      padding: 1rem !important;
    }}
    section[data-testid="stFileUploader"] div {{
      background: var(--surface) !important;
    }}
    section[data-testid="stFileUploader"] label {{
      color: var(--text2) !important;
      font-size: 0.85rem !important;
    }}
    section[data-testid="stFileUploader"] button,
    section[data-testid="stFileUploader"] button[kind="primary"],
    section[data-testid="stFileUploader"] button[kind="secondary"] {{
      background: var(--surface) !important;
      border: 1px solid var(--border) !important;
      color: var(--text) !important;
      border-radius: var(--r-sm) !important;
      font-family: 'Outfit', sans-serif !important;
      font-size: 0.9rem !important;
      padding: 0.5rem 1rem !important;
      transition: all 0.2s ease !important;
    }}
    section[data-testid="stFileUploader"] button:hover {{
      border-color: var(--em) !important;
      background: color-mix(in srgb, var(--em) 8%, var(--surface)) !important;
      color: var(--text) !important;
    }}
    section[data-testid="stFileUploader"] small {{
      color: var(--text3) !important;
    }}

    /* ── INSIGHT CARD ── */
    .insight-card {{
      position: relative; overflow: hidden;
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 3px solid var(--em);
      border-radius: var(--r-md);
      padding: 1.1rem 1.2rem;
      margin: 1rem 0;
      animation: insightSlide 0.45s cubic-bezier(0.22,1,0.36,1) both;
    }}
    @keyframes insightSlide {{
      from {{ opacity: 0; transform: translateX(-24px); }}
      to   {{ opacity: 1; transform: translateX(0); }}
    }}
    .insight-card::after {{
      content: '';
      position: absolute; top: 0; left: 0; right: 0; height: 1px;
      background: linear-gradient(90deg, var(--em), transparent 60%);
    }}
    .insight-label {{
      font-size: 0.68rem; letter-spacing: 0.14em; text-transform: uppercase;
      color: var(--em); font-weight: 700; margin-bottom: 0.42rem;
    }}
    .insight-text {{
      color: var(--text); font-size: 1.22rem; font-weight: 600;
      line-height: 1.4; margin-bottom: 0.5rem;
    }}
    .insight-meta {{
      display: flex; justify-content: space-between; align-items: center;
      gap: 0.5rem; flex-wrap: wrap;
      color: var(--text2); font-size: 0.87rem;
    }}
    .time-chip {{
      padding: 0.18rem 0.6rem;
      border: 1px solid var(--border); border-radius: var(--r-pill);
      color: var(--em); font-family: 'JetBrains Mono', monospace;
      font-size: 0.73rem; background: var(--surface2);
    }}

    /* ── CHART SHELL ── */
    .chart-shell {{
      border: 1px solid var(--border); border-radius: var(--r-md);
      background: var(--surface);
      padding: 0.3rem 0.5rem;
      box-shadow: 0 8px 32px color-mix(in srgb, var(--bg) 60%, transparent);
      margin: 0.6rem 0 1rem;
      animation: chartReveal 0.5s cubic-bezier(0.22,1,0.36,1) both;
    }}
    @keyframes chartReveal {{
      from {{ opacity: 0; transform: translateY(12px) scale(0.99); }}
      to   {{ opacity: 1; transform: translateY(0) scale(1); }}
    }}

    /* ── SECTION HEADER ── */
    .section-header {{
      display: flex; align-items: center; gap: 0.65rem;
      margin: 1.8rem 0 0.85rem;
    }}
    .section-dot {{
      width: 8px; height: 8px; border-radius: 50%;
      background: linear-gradient(135deg, var(--em), var(--in));
      box-shadow: 0 0 8px var(--glow1);
      animation: dotPulse 2s ease-in-out infinite;
    }}
    @keyframes dotPulse {{
      0%,100% {{ transform: scale(1); }} 50% {{ transform: scale(1.4); }}
    }}
    .section-title {{
      font-size: 0.88rem; font-weight: 700; letter-spacing: 0.06em;
      text-transform: uppercase; color: var(--text2);
    }}
    .section-line {{
      flex: 1; height: 1px; background: var(--border);
    }}

    /* ── KPI CARDS ── */
    .kpi-grid {{
      display: grid; grid-template-columns: repeat(4,1fr); gap: 12px;
      margin-bottom: 1.4rem;
    }}
    .kpi-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--r-md); padding: 1rem 1.1rem;
      position: relative; overflow: hidden;
      animation: kpiReveal 0.5s cubic-bezier(0.22,1,0.36,1) both;
      transition: transform 0.22s ease, box-shadow 0.22s ease;
      cursor: default;
    }}
    .kpi-card:hover {{
      transform: translateY(-4px);
      box-shadow: 0 12px 32px color-mix(in srgb, var(--bg) 55%, transparent);
    }}
    .kpi-card::before {{
      content: ''; position: absolute;
      top: 0; left: 0; right: 0; height: 2px;
    }}
    .kpi-card.k1::before {{ background: linear-gradient(90deg, var(--em), transparent); }}
    .kpi-card.k2::before {{ background: linear-gradient(90deg, var(--in), transparent); }}
    .kpi-card.k3::before {{ background: linear-gradient(90deg, var(--am), transparent); }}
    .kpi-card.k4::before {{ background: linear-gradient(90deg, var(--ro), transparent); }}
    @keyframes kpiReveal {{
      from {{ opacity: 0; transform: translateY(16px); }}
      to   {{ opacity: 1; transform: translateY(0); }}
    }}
    .kpi-card:nth-child(1) {{ animation-delay: 0.05s; }}
    .kpi-card:nth-child(2) {{ animation-delay: 0.12s; }}
    .kpi-card:nth-child(3) {{ animation-delay: 0.19s; }}
    .kpi-card:nth-child(4) {{ animation-delay: 0.26s; }}
    .kpi-label {{
      font-size: 0.68rem; letter-spacing: 0.1em; text-transform: uppercase;
      color: var(--text2); font-weight: 600; margin-bottom: 0.55rem;
    }}
    .kpi-num {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 1.55rem; font-weight: 700; color: var(--text);
      line-height: 1; margin-bottom: 0.4rem;
    }}
    .kpi-sub {{ font-size: 0.76rem; color: var(--muted); }}
    .kpi-sparkline {{
      position: absolute; bottom: 0; right: 0; left: 0; height: 32px;
      opacity: 0.25;
    }}

    /* ── BRIEF CARDS ── */
    .brief-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--r-md); padding: 1rem;
      transition: all 0.22s ease;
      animation: briefReveal 0.5s cubic-bezier(0.22,1,0.36,1) both;
    }}
    .brief-card:hover {{
      border-color: var(--em); transform: translateY(-4px);
      box-shadow: 0 8px 24px var(--glow1);
    }}
    @keyframes briefReveal {{
      from {{ opacity: 0; transform: translateY(10px); }}
      to   {{ opacity: 1; transform: translateY(0); }}
    }}
    .brief-icon {{ font-size: 1.5rem; margin-bottom: 0.35rem; }}
    .brief-metric {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 1.08rem; font-weight: 700; color: var(--text);
      margin-bottom: 0.2rem; line-height: 1.3;
    }}
    .brief-label {{
      font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.09em;
      color: var(--text2); margin-bottom: 0.2rem;
    }}
    .brief-sub {{ font-size: 0.82rem; color: var(--muted); line-height: 1.4; }}

    /* ── RISK PILLS ── */
    .risk-strip {{
      display: flex; gap: 0.65rem; align-items: center; flex-wrap: wrap;
      border: 1px solid var(--border); border-radius: var(--r-md);
      background: var(--surface); padding: 0.8rem 1rem;
      margin: 0.4rem 0 1.2rem;
    }}
    .risk-label {{ font-size: 0.75rem; color: var(--text2); font-weight: 600; }}
    .r-pill {{
      border-radius: var(--r-pill); font-size: 0.78rem; font-weight: 600;
      padding: 0.22rem 0.65rem; display: inline-flex; gap: 0.35rem;
      align-items: center; border: 1px solid transparent;
      transition: transform 0.2s ease, box-shadow 0.2s ease;
    }}
    .r-pill:hover {{ transform: scale(1.06); }}
    .r-pill.low {{
      background: color-mix(in srgb, var(--em) 14%, var(--surface2));
      border-color: color-mix(in srgb, var(--em) 35%, var(--border));
      color: var(--em);
    }}
    .r-pill.med {{
      background: color-mix(in srgb, var(--am) 14%, var(--surface2));
      border-color: color-mix(in srgb, var(--am) 35%, var(--border));
      color: var(--am);
    }}
    .r-pill.hi {{
      background: color-mix(in srgb, var(--ro) 14%, var(--surface2));
      border-color: color-mix(in srgb, var(--ro) 35%, var(--border));
      color: var(--ro);
      animation: riskPulse 2s ease-in-out infinite;
    }}
    @keyframes riskPulse {{
      0%,100% {{ box-shadow: none; }}
      50%      {{ box-shadow: 0 0 10px color-mix(in srgb, var(--ro) 40%, transparent); }}
    }}
    .r-count {{
      background: var(--surface2); border: 1px solid var(--border);
      border-radius: var(--r-pill); padding: 0.05rem 0.4rem;
      font-size: 0.7rem; color: var(--text2); font-family: 'JetBrains Mono', monospace;
    }}

    /* ── FORECAST TILES ── */
    .fc-tile {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--r-md); padding: 0.85rem 1rem;
      margin-bottom: 0.7rem;
      animation: fcTileReveal 0.4s cubic-bezier(0.22,1,0.36,1) both;
      transition: transform 0.22s ease;
    }}
    .fc-tile:hover {{ transform: translateX(4px); border-color: var(--border-b); }}
    @keyframes fcTileReveal {{
      from {{ opacity: 0; transform: translateX(-10px); }}
      to   {{ opacity: 1; transform: translateX(0); }}
    }}
    .fc-label {{ font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted); margin-bottom: 0.2rem; }}
    .fc-val {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 1.38rem; font-weight: 700; color: var(--text);
    }}

    /* ── WELCOME STATE ── */
    .welcome-section {{ animation: fadeUp 0.7s 0.3s both; }}
    .welcome-msg {{ text-align: center; color: var(--text2); font-size: 1rem; margin: 0.5rem 0 1.4rem; }}
    .feat-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--r-md); padding: 1.1rem;
      text-align: center; transition: all 0.22s ease;
    }}
    .feat-card:hover {{
      border-color: var(--em); transform: translateY(-5px);
      box-shadow: 0 10px 28px var(--glow1);
    }}
    .feat-icon {{ font-size: 1.8rem; margin-bottom: 0.45rem; }}
    .feat-title {{ font-size: 0.95rem; font-weight: 700; color: var(--text); margin-bottom: 0.3rem; }}
    .feat-desc {{ font-size: 0.85rem; color: var(--text2); line-height: 1.5; }}

    /* ── DOWNLOAD BUTTONS ── */
    .stDownloadButton > button {{
      border-radius: var(--r-pill) !important;
      border: 1px solid var(--border) !important;
      background: var(--surface) !important;
      color: var(--text2) !important;
      font-family: 'Outfit', sans-serif !important;
      transition: all 0.22s ease !important;
    }}
    .stDownloadButton > button:hover {{
      border-color: var(--em) !important;
      color: var(--text) !important;
    }}

    /* ── EXPANDER ── */
    [data-testid="stExpander"] {{
      border: 1px solid var(--border) !important;
      border-radius: var(--r-sm) !important;
      background: var(--surface) !important;
    }}

    /* ── STATUS BAR ── */
    .status-bar {{
      display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;
      font-size: 0.8rem; color: var(--text2); margin-bottom: 1rem;
      border: 1px solid var(--border); border-radius: var(--r-pill);
      background: var(--surface); padding: 0.4rem 0.9rem;
      width: fit-content;
    }}
    .status-dot {{ width: 6px; height: 6px; border-radius: 50%; background: var(--em); animation: dotBlink 1.5s ease-in-out infinite; }}
    .status-sep {{ color: var(--border-b); }}

    /* ── DATE PICKERS ── */
    div[data-testid="stDateInput"] input {{
      background: var(--surface) !important;
      border: 1px solid var(--border) !important;
      color: var(--text) !important;
      border-radius: var(--r-sm) !important;
    }}

    /* ── GLOBAL ANIMATIONS ── */
    @keyframes fadeUp {{
      from {{ opacity: 0; transform: translateY(18px); }}
      to   {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes fadeIn {{
      from {{ opacity: 0; }} to {{ opacity: 1; }}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# ============================================================
# UI COMPONENTS
# ============================================================

def render_nav(theme: str) -> None:
    next_theme = "light" if theme == "dark" else "dark"
    icon = "☀️" if theme == "dark" else "🌙"
    st.markdown(f"""
    <div class="nav-bar">
      <div class="nav-spacer"></div>
      <div class="nav-logo">
        <div class="nav-orb"></div>
        <span class="nav-wordmark">Hoplytics</span>
        <span class="nav-tagline">Conversational Data Intelligence</span>
      </div>
      <div class="nav-right">
        <a href="?theme={next_theme}" style="
          display:inline-flex; align-items:center; justify-content:center;
          width:34px; height:34px; border-radius:50%;
          border:1px solid var(--border); background:var(--surface2);
          font-size:0.95rem; text-decoration:none; color:inherit;
          transition:all 0.2s ease;
        " title="Switch theme">{icon}</a>
      </div>
    </div>
    """, unsafe_allow_html=True)


def render_hero() -> None:
    # Generate particles
    particles_html = ""
    import random
    random.seed(42)
    for i in range(18):
        left = random.randint(5, 95)
        top  = random.randint(10, 90)
        dur  = round(random.uniform(6, 14), 1)
        delay = round(random.uniform(0, 8), 1)
        color = random.choice(["var(--em)", "var(--in)", "var(--am)"])
        size = random.choice(["2px", "3px", "2px"])
        particles_html += f'<div class="particle" style="left:{left}%;top:{top}%;--dur:{dur}s;--delay:{delay}s;background:{color};width:{size};height:{size};"></div>'

    st.markdown(f"""
    <section class="hero-section">
      <div class="hero-mesh"></div>
      <div class="hero-particles">{particles_html}</div>
      <div class="hero-body">
        <div class="hero-eyebrow">
          <span class="hero-eyebrow-dot"></span>
          Built for Rabbitt AI · AI PM Challenge
        </div>
        <h1 class="hero-title">Talk to Your Data</h1>
        <p class="hero-sub">Get instant insights with charts. No SQL required.</p>
        <div class="hero-chips">
          <span class="hero-chip">🏨 Hospitality</span>
          <span class="hero-chip">📊 Retail</span>
          <span class="hero-chip">🏭 Operations</span>
          <span class="hero-chip">💼 Finance</span>
        </div>
      </div>
    </section>
    """, unsafe_allow_html=True)


def render_upload_zone() -> Optional[Any]:
    _, col, _ = st.columns([1, 2, 1])
    with col:
        st.markdown('<div class="upload-zone"><div class="upload-hint">📂 Drop your enterprise CSV here</div>', unsafe_allow_html=True)
        uploaded = st.file_uploader("Upload CSV", type=["csv"], label_visibility="collapsed")
        st.markdown("</div>", unsafe_allow_html=True)
    return uploaded


def render_welcome_state() -> None:
    st.markdown('<div class="welcome-section">', unsafe_allow_html=True)
    st.markdown('<p class="welcome-msg">Upload your CSV to start — or use the sample dataset from the sidebar.</p>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    features = [
        ("⚡", "5-Second Answers", "Ask plain-English questions and get exact numeric answers with charts instantly."),
        ("📊", "Auto Visualizations", "Bar, trend, scatter and area charts auto-selected from your query intent."),
        ("🧠", "Executive Briefing", "Anomaly detection, risk radar, and revenue forecasts — decision-ready."),
    ]
    for col, (icon, title, desc) in zip([c1, c2, c3], features):
        with col:
            st.markdown(f"""
            <div class="feat-card">
              <div class="feat-icon">{icon}</div>
              <div class="feat-title">{title}</div>
              <div class="feat-desc">{desc}</div>
            </div>""", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def render_kpis(df: pd.DataFrame) -> None:
    total_rev    = float(df["revenue"].sum()) if "revenue" in df.columns else 0.0
    total_profit = float(df["profit"].sum())  if "profit" in df.columns else 0.0
    avg_csat     = float(df["customer_satisfaction"].mean()) if "customer_satisfaction" in df.columns else 0.0
    high_risk    = int((df["supply_delay_risk"].astype(str).str.lower() == "high").sum()) if "supply_delay_risk" in df.columns else 0

    def fmt(v, k):
        if k == "currency":
            if abs(v) >= 1_000_000: return f"₹{v/1_000_000:.2f}M"
            return f"₹{v:,.0f}"
        if k == "csat": return f"{v:.2f}/10"
        return f"{int(v):,}"

    cards = [
        ("k1", "💰", "Total Revenue", fmt(total_rev, "currency"), "Aggregate volume", total_rev, "currency"),
        ("k2", "📈", "Total Profit",  fmt(total_profit, "currency"), "Net performance", total_profit, "currency"),
        ("k3", "⭐", "Avg CSAT",      fmt(avg_csat, "csat"), "Customer sentiment", avg_csat, "csat"),
        ("k4", "⚠️", "High Risk",     fmt(high_risk, "count"), "Supply chain risk", high_risk, "count"),
    ]

    components.html(f"""
    <html><head>
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@600;700&family=JetBrains+Mono:wght@500;700&display=swap');
    *{{box-sizing:border-box;margin:0;}}
    body{{background:transparent;font-family:'Outfit',sans-serif;}}
    .grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;}}
    .card{{
      background:{'#0F1520' if st.session_state.get('theme','light')=='dark' else '#FFFFFF'};
      border:1px solid {'#1E2D40' if st.session_state.get('theme','light')=='dark' else '#E2E8F0'};
      border-radius:14px;padding:14px 16px;position:relative;overflow:hidden;
      animation:up .5s cubic-bezier(.22,1,.36,1) both;
      transition:transform .22s ease,box-shadow .22s ease;
    }}
    .card:hover{{transform:translateY(-4px);box-shadow:0 12px 28px rgba(0,0,0,.25);}}
    .card:nth-child(1){{animation-delay:.05s;border-top:2px solid {ACCENT_PRIMARY};}}
    .card:nth-child(2){{animation-delay:.12s;border-top:2px solid {ACCENT_SECONDARY};}}
    .card:nth-child(3){{animation-delay:.19s;border-top:2px solid {WARNING_COLOR};}}
    .card:nth-child(4){{animation-delay:.26s;border-top:2px solid {DANGER_COLOR};}}
    .lbl{{font-size:.66rem;letter-spacing:.1em;text-transform:uppercase;
          color:{'#8899B4' if st.session_state.get('theme','light')=='dark' else '#475569'};
          font-weight:600;margin-bottom:.45rem;}}
    .num{{font-family:'JetBrains Mono',monospace;
          font-size:1.45rem;font-weight:700;
          color:{'#F0F4FC' if st.session_state.get('theme','light')=='dark' else '#0F172A'};
          line-height:1;margin-bottom:.35rem;}}
    .sub{{font-size:.74rem;color:{'#3D5070' if st.session_state.get('theme','light')=='dark' else '#94A3B8'};}}
    @keyframes up{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:translateY(0)}}}}
    </style></head><body>
    <div class="grid">
      <div class="card"><div class="lbl">💰 Total Revenue</div><div class="num" data-t="{total_rev}" data-k="currency">—</div><div class="sub">Aggregate volume</div></div>
      <div class="card"><div class="lbl">📈 Total Profit</div><div class="num" data-t="{total_profit}" data-k="currency">—</div><div class="sub">Net performance</div></div>
      <div class="card"><div class="lbl">⭐ Avg CSAT</div><div class="num" data-t="{avg_csat}" data-k="csat">—</div><div class="sub">Customer sentiment</div></div>
      <div class="card"><div class="lbl">⚠️ High Risk</div><div class="num" data-t="{high_risk}" data-k="count">—</div><div class="sub">Supply chain risk</div></div>
    </div>
    <script>
    const fmt=(v,k)=>{{
      if(k==='currency'){{
        if(Math.abs(v)>=1e6) return '₹'+(v/1e6).toFixed(2)+'M';
        return '₹'+Math.round(v).toLocaleString();
      }}
      if(k==='csat') return Number(v).toFixed(2)+'/10';
      return Math.round(v).toLocaleString();
    }};
    const ease=t=>1-Math.pow(1-t,3);
    document.querySelectorAll('.num').forEach(el=>{{
      const target=+el.dataset.t||0, kind=el.dataset.k||'count';
      const dur=900, s=performance.now();
      const step=now=>{{
        const p=Math.min((now-s)/dur,1);
        el.textContent=fmt(target*ease(p),kind);
        if(p<1) requestAnimationFrame(step);
      }};
      requestAnimationFrame(step);
    }});
    </script>
    </body></html>
    """, height=118, scrolling=False)


def get_plotly_style(theme: str) -> dict:
    p = PALETTES[theme]
    return dict(
        template="plotly_dark" if theme == "dark" else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Outfit, sans-serif", color=p["text_primary"], size=12),
        xaxis=dict(gridcolor=p["chart_grid"], zeroline=False, showline=False),
        yaxis=dict(gridcolor=p["chart_grid"], zeroline=False, showline=False),
        margin=dict(t=42, b=30, l=36, r=16),
        hoverlabel=dict(
            bgcolor=p["surface2"],
            bordercolor=p["border_bright"],
            font_family="Outfit, sans-serif",
            font_size=12,
        ),
    )


def style_fig(fig: go.Figure, theme: str) -> go.Figure:
    fig.update_layout(**get_plotly_style(theme))
    return fig


def render_answer(result: dict, elapsed_ms: float) -> None:
    answer = result.get("answer", "")
    expl   = result.get("explanation", "")
    engine = result.get("query_engine_label", "Deterministic")
    st.markdown(f"""
    <div class="insight-card">
      <div class="insight-label">✦ INSIGHT</div>
      <div class="insight-text">{answer}</div>
      <div class="insight-meta">
        <span>{expl}</span>
        <span>
          <span class="time-chip">{elapsed_ms:.1f} ms</span>
          <span class="time-chip">{engine}</span>
        </span>
      </div>
    </div>
    """, unsafe_allow_html=True)


def render_quick_chips(df: pd.DataFrame) -> str:
    if {"city", "occupancy_rate"}.issubset(df.columns):
        chips = [
            "Which city had the highest revenue in Q1?",
            "Show revenue trend over last 12 months.",
            "Compare occupancy rate by city.",
            "Show high risk supply chain records.",
            "Top business unit by profit.",
        ]
    else:
        chips = [
            "Which region had the highest revenue in Q1?",
            "Show profit trend over time.",
            "Compare revenue by product line.",
            "Show high risk supply chain records.",
            "Top business unit by profit.",
        ]
    cols = st.columns(5)
    chosen = st.session_state.get("question", "")
    for i, chip in enumerate(chips):
        with cols[i]:
            if st.button(chip, key=f"chip_{i}", use_container_width=True):
                chosen = chip
                st.session_state["question"] = chip
                st.session_state["question_input"] = chip
    return chosen


def render_section_header(title: str) -> None:
    st.markdown(f"""
    <div class="section-header">
      <div class="section-dot"></div>
      <div class="section-title">{title}</div>
      <div class="section-line"></div>
    </div>
    """, unsafe_allow_html=True)


def render_voice_input(theme: str) -> None:
    p = PALETTES[theme]
    components.html(
        f"""
        <style>
          body {{
            margin: 0;
            background: transparent;
            font-family: Outfit, system-ui, sans-serif;
          }}
          .voice-wrap {{
            border: 1px solid {p["border_bright"]};
            border-radius: 999px;
            background: linear-gradient(120deg, {p["surface2"]}, {p["surface"]});
            padding: 6px 10px;
          }}
          .voice-row {{
            display:flex;
            align-items:center;
            gap:10px;
            justify-content:space-between;
            flex-wrap: wrap;
          }}
          .voice-mode-wrap {{
            display:flex;
            align-items:center;
            gap:8px;
            flex-wrap:wrap;
          }}
          .voice-select {{
            border:1px solid {p["border_bright"]};
            border-radius:999px;
            background:{p["surface"]};
            color:{p["text_secondary"]};
            font-size:11px;
            font-weight:500;
            padding:6px 10px;
            min-width:120px;
          }}
          .voice-select:focus {{
            outline:none;
            border-color:{ACCENT_PRIMARY};
          }}
          .voice-btn {{
            border:1px solid {p["border_bright"]};
            border-radius:999px;
            background:{p["surface"]};
            color:{p["text_primary"]};
            font-size:12px;
            font-weight:600;
            padding:6px 12px;
            cursor:pointer;
            transition: all .25s ease;
          }}
          .voice-btn:hover {{
            border-color:{ACCENT_PRIMARY};
            box-shadow:0 0 0 2px rgba(16,185,129,0.18);
          }}
          .voice-btn.listening {{
            border-color:{DANGER_COLOR};
            background:rgba(244,63,94,0.12);
            animation:pulseMic 1.2s ease-in-out infinite;
          }}
          .voice-meta {{
            display:flex;
            align-items:center;
            gap:7px;
            color:{p["text_secondary"]};
            font-size:12px;
          }}
          .voice-dot {{
            width:7px;
            height:7px;
            border-radius:999px;
            background:{ACCENT_PRIMARY};
            box-shadow:0 0 0 3px rgba(16,185,129,0.18);
          }}
          .voice-hint {{
            color:{p["text_muted"]};
            font-size:11px;
            margin-left:auto;
          }}
          @keyframes pulseMic {{
            0%,100% {{ transform: scale(1); box-shadow: 0 0 0 0 rgba(244,63,94,.22); }}
            50% {{ transform: scale(1.03); box-shadow: 0 0 0 7px rgba(244,63,94,.06); }}
          }}
        </style>
        <div class="voice-wrap">
          <div class="voice-row">
            <div class="voice-mode-wrap">
              <button id="typeBtn" class="voice-btn" type="button">⌨ Type</button>
              <button id="voiceBtn" class="voice-btn" type="button">🎤 Voice</button>
              <select id="sttLang" class="voice-select" title="Speech language">
                <option value="en-IN" selected>EN (India)</option>
                <option value="en-US">EN (US)</option>
                <option value="en-GB">EN (UK)</option>
                <option value="hi-IN">Hindi (India)</option>
              </select>
            </div>
            <div class="voice-meta">
              <span class="voice-dot"></span>
              <span id="voiceStatus">Choose Type or Voice query</span>
            </div>
            <span class="voice-hint">Chrome/Safari desktop</span>
          </div>
        </div>
        <script>
          (function() {{
            const rootDoc = window.parent.document;
            const typeBtn = document.getElementById("typeBtn");
            const btn = document.getElementById("voiceBtn");
            const status = document.getElementById("voiceStatus");
            const sttLang = document.getElementById("sttLang");
            const SpeechRecognition =
              window.parent.SpeechRecognition ||
              window.parent.webkitSpeechRecognition ||
              window.SpeechRecognition ||
              window.webkitSpeechRecognition;

            if (!SpeechRecognition) {{
              status.textContent = "Speech recognition not supported in this browser";
              btn.disabled = true;
              btn.style.opacity = 0.55;
              return;
            }}

            const rec = new SpeechRecognition();
            rec.lang = sttLang ? sttLang.value : "en-IN";
            rec.continuous = false;
            rec.interimResults = true;
            rec.maxAlternatives = 1;

            let listening = false;
            let finalText = "";

            const setListening = (state) => {{
              listening = state;
              if (listening) {{
                btn.classList.add("listening");
                btn.textContent = "⏹ Stop";
                status.textContent = "Listening… speak now";
              }} else {{
                btn.classList.remove("listening");
                btn.textContent = "🎤 Voice";
              }}
            }};

            const findQueryInput = () => {{
              const selectors = [
                'input[aria-label="Ask a question"]',
                'input[placeholder*="highest revenue"]',
                'div[data-testid="stTextInput"] input',
              ];
              let input = null;
              for (const sel of selectors) {{
                const nodes = rootDoc.querySelectorAll(sel);
                for (const n of nodes) {{
                  const visible = n.offsetParent !== null || n === rootDoc.activeElement;
                  if (visible) {{
                    input = n;
                    break;
                  }}
                }}
                if (input) break;
              }}
              return input;
            }};

            const applyToStreamlitInput = (query) => {{
              const input = findQueryInput();

              if (!input) {{
                status.textContent = "Captured, but query input not found.";
                return;
              }}

              try {{
                const setterHost = window.parent.HTMLInputElement || window.HTMLInputElement;
                const valueSetter = Object.getOwnPropertyDescriptor(setterHost.prototype, "value").set;
                valueSetter.call(input, query);
              }} catch (err) {{
                input.value = query;
              }}

              try {{
                input.dispatchEvent(new InputEvent("input", {{
                  bubbles: true,
                  data: query,
                  inputType: "insertText",
                }}));
              }} catch (err) {{
                // InputEvent may not be supported in older Safari versions.
              }}
              input.dispatchEvent(new Event("input", {{ bubbles: true }}));
              input.dispatchEvent(new Event("change", {{ bubbles: true }}));
              input.focus();

              setTimeout(() => {{
                const ev = {{ key: "Enter", code: "Enter", which: 13, keyCode: 13, bubbles: true }};
                input.dispatchEvent(new KeyboardEvent("keydown", ev));
                input.dispatchEvent(new KeyboardEvent("keypress", ev));
                input.dispatchEvent(new KeyboardEvent("keyup", ev));
                input.blur();
                status.textContent = "Query submitted.";
              }}, 120);
            }};

            if (typeBtn) {{
              typeBtn.addEventListener("click", () => {{
                const input = findQueryInput();
                if (!input) {{
                  status.textContent = "Query box not found.";
                  return;
                }}
                input.focus();
                status.textContent = "Type mode active.";
              }});
            }}

            if (sttLang) {{
              sttLang.addEventListener("change", () => {{
                rec.lang = sttLang.value || "en-IN";
                status.textContent = "Speech language set to " + rec.lang;
              }});
            }}

            btn.addEventListener("click", () => {{
              if (listening) {{
                rec.stop();
                return;
              }}
              finalText = "";
              try {{
                rec.start();
              }} catch (e) {{
                status.textContent = "Mic start failed. Allow microphone permission.";
              }}
            }});

            rec.onstart = () => setListening(true);

            rec.onresult = (event) => {{
              let interim = "";
              for (let i = event.resultIndex; i < event.results.length; i++) {{
                const t = event.results[i][0].transcript || "";
                if (event.results[i].isFinal) finalText += t + " ";
                else interim += t;
              }}
              const preview = (finalText + " " + interim).trim();
              if (preview) status.textContent = "Heard: " + preview;
            }};

            rec.onerror = (event) => {{
              setListening(false);
              const code = event && event.error ? event.error : "unknown";
              status.textContent = "Voice error: " + code;
            }};

            rec.onend = () => {{
              setListening(false);
              const query = (finalText || "").trim();
              if (!query) {{
                if (!status.textContent.startsWith("Voice error")) {{
                  status.textContent = "No speech detected. Try again.";
                }}
                return;
              }}
              status.textContent = "Captured. Applying query…";
              try {{
                window.parent.localStorage.setItem("hoplytics_auto_speak", "1");
              }} catch (e) {{
                // ignore storage errors
              }}
              applyToStreamlitInput(query);
            }};
          }})();
        </script>
        """,
        height=64,
        scrolling=False,
    )


def render_voice_output(text: str, theme: str) -> None:
    if not text:
        return
    p = PALETTES[theme]
    # Strip basic markdown markers so speech sounds cleaner.
    cleaned_text = re.sub(r"[*_`#]+", "", text)
    safe = json.dumps(cleaned_text)
    components.html(
        f"""
        <div style="display:flex; flex-direction:column; align-items:flex-end; gap:6px; margin-top:-4px; margin-bottom:6px;">
          <div style="display:flex; justify-content:flex-end; gap:8px; align-items:center;">
          <select id="ttsVoiceSel" title="Voice style"
            style="
              border:1px solid {p['border_bright']};
              background:{p['surface']};
              color:{p['text_secondary']};
              border-radius:999px;
              font-family:Outfit, sans-serif;
              font-size:11px;
              font-weight:600;
              padding:6px 10px;
              min-width:140px;
            ">
            <option value="">Default voice</option>
          </select>
          <button id="speakInsightBtn" type="button"
            style="
              border:1px solid {p['border_bright']};
              background:{p['surface2']};
              color:{p['text_primary']};
              border-radius:999px;
              font-family:Outfit, sans-serif;
              font-size:12px;
              font-weight:600;
              padding:6px 12px;
              cursor:pointer;
            ">
            🔊 Read Insight
          </button>
          <button id="stopInsightBtn" type="button"
            style="
              border:1px solid {p['border_bright']};
              background:{p['surface']};
              color:{p['text_secondary']};
              border-radius:999px;
              font-family:Outfit, sans-serif;
              font-size:12px;
              font-weight:600;
              padding:6px 12px;
              cursor:pointer;
            ">
            ⏹ Stop
          </button>
          </div>
          <div id="ttsStatus" style="
            font-family:Outfit, sans-serif;
            font-size:11px;
            color:{p['text_muted']};
            padding-right:2px;
          ">Voice ready.</div>
        </div>
        <script>
          (function() {{
            const btn = document.getElementById("speakInsightBtn");
            const stopBtn = document.getElementById("stopInsightBtn");
            const voiceSel = document.getElementById("ttsVoiceSel");
            const status = document.getElementById("ttsStatus");
            const synth = window.speechSynthesis || null;
            if (!btn || !synth) {{
              if (btn) btn.style.display = "none";
              if (stopBtn) stopBtn.style.display = "none";
              if (voiceSel) voiceSel.style.display = "none";
              if (status) status.textContent = "Speech output unsupported in this browser.";
              return;
            }}
            const text = {safe};
            const setStatus = (msg) => {{
              if (status) status.textContent = msg;
            }};
            let voices = [];
            const fillVoiceOptions = () => {{
              if (!voiceSel) return;
              voices = (synth.getVoices ? synth.getVoices() : []) || [];
              const keep = voices.filter(v => /^en/i.test(v.lang));
              const selectedBefore = voiceSel.value || "";
              voiceSel.innerHTML = '<option value=\"\">Default voice</option>';
              keep.forEach((v, idx) => {{
                const opt = document.createElement("option");
                opt.value = String(idx);
                opt.textContent = v.name + " (" + v.lang + ")";
                voiceSel.appendChild(opt);
              }});
              let persisted = "";
              try {{
                persisted = window.parent.localStorage.getItem("hoplytics_tts_voice") || "";
              }} catch (e) {{
                persisted = "";
              }}
              const nextVal = persisted || selectedBefore;
              if (nextVal && Array.from(voiceSel.options).some(o => o.value === nextVal)) {{
                voiceSel.value = nextVal;
              }}
            }};
            fillVoiceOptions();
            if ("onvoiceschanged" in synth) {{
              synth.onvoiceschanged = fillVoiceOptions;
            }}
            const pickVoice = () => {{
              const allVoices = synth.getVoices ? synth.getVoices() : [];
              if (!allVoices || !allVoices.length) return null;
              if (voiceSel && voiceSel.value !== "") {{
                const idx = parseInt(voiceSel.value, 10);
                const english = allVoices.filter(v => /^en/i.test(v.lang));
                if (!Number.isNaN(idx) && english[idx]) return english[idx];
              }}
              return (
                allVoices.find(v => /^en-IN$/i.test(v.lang)) ||
                allVoices.find(v => /^en-US$/i.test(v.lang)) ||
                allVoices.find(v => /^en-GB$/i.test(v.lang)) ||
                allVoices.find(v => /^en/i.test(v.lang)) ||
                null
              );
            }};
            const speak = () => {{
              if (!text || !text.trim()) {{
                setStatus("No text available to read.");
                return;
              }}
              try {{
                synth.cancel();
                synth.resume();
                const U = window.SpeechSynthesisUtterance;
                const u = new U(text);
                u.rate = 1.0;
                u.pitch = 1.0;
                u.volume = 1.0;
                u.lang = "en-IN";
                const selected = pickVoice();
                if (selected) u.voice = selected;
                u.onstart = () => setStatus("Speaking...");
                u.onend = () => setStatus("Done speaking.");
                u.onerror = () => setStatus("Speech failed. Click Read Insight again.");
                synth.speak(u);
                setTimeout(() => {{
                  if (!synth.speaking) {{
                    setStatus("Auto-play blocked by browser. Click Read Insight.");
                  }}
                }}, 280);
              }} catch (e) {{
                setStatus("Speech failed. Check browser audio settings.");
              }}
            }};

            if (voiceSel) {{
              voiceSel.addEventListener("change", () => {{
                try {{
                  window.parent.localStorage.setItem("hoplytics_tts_voice", voiceSel.value || "");
                }} catch (e) {{
                  // ignore storage issues
                }}
                setStatus("Voice style updated.");
              }});
            }}

            btn.addEventListener("click", () => {{
              speak();
            }});

            if (stopBtn) {{
              stopBtn.addEventListener("click", () => {{
                try {{
                  synth.cancel();
                  setStatus("Stopped.");
                }} catch (e) {{
                  setStatus("Could not stop speech.");
                }}
              }});
            }}

            // Auto-read after a successful voice query capture.
            try {{
              const shouldAutoSpeak = (window.parent && window.parent.localStorage && window.parent.localStorage.getItem("hoplytics_auto_speak") === "1");
              if (shouldAutoSpeak) {{
                setTimeout(() => speak(), 220);
                window.parent.localStorage.setItem("hoplytics_auto_speak", "0");
              }}
            }} catch (e) {{
              // ignore storage errors
            }}
          }})();
        </script>
        """,
        height=38,
        scrolling=False,
    )


def render_risk_radar(df: pd.DataFrame) -> None:
    low = med = high = 0
    if "supply_delay_risk" in df.columns:
        r = df["supply_delay_risk"].astype(str).str.lower()
        low  = int((r == "low").sum())
        med  = int((r == "medium").sum())
        high = int((r == "high").sum())
    st.markdown(f"""
    <div class="risk-strip">
      <span class="risk-label">Supply Chain Risk</span>
      <span class="r-pill low">● Low <span class="r-count">{low}</span></span>
      <span class="r-pill med">● Medium <span class="r-count">{med}</span></span>
      <span class="r-pill hi">● High <span class="r-count">{high}</span></span>
    </div>
    """, unsafe_allow_html=True)


def render_exec_briefing(df: pd.DataFrame) -> None:
    insights, _ = generate_executive_summary(df)
    icon_map = {
        "revenue": ("💰", "Revenue"),
        "top":     ("🏆", "Top Performer"),
        "profit":  ("📈", "Profit"),
        "satisfaction": ("⭐", "CSAT"),
        "risk":    ("⚠️", "Risk"),
        "increased": ("↗", "Trend"),
        "decreased": ("↘", "Trend"),
    }
    cards = []
    for item in insights[:6]:
        icon, label = "📌", "Insight"
        for key, (ic, lb) in icon_map.items():
            if key in item.lower():
                icon, label = ic, lb
                break
        metric = item.split(" is ")[-1].split(" across")[0].split(" with")[0].replace(".", "")
        sub = item.replace(metric, "").strip().lstrip("is ").strip(".").strip()
        cards.append((icon, metric, label, sub[:60]))

    rows = [cards[i:i+3] for i in range(0, len(cards), 3)]
    for row in rows:
        cols = st.columns(3)
        for idx, (icon, metric, label, sub) in enumerate(row):
            with cols[idx]:
                st.markdown(f"""
                <div class="brief-card">
                  <div class="brief-icon">{icon}</div>
                  <div class="brief-metric">{metric}</div>
                  <div class="brief-label">{label}</div>
                  <div class="brief-sub">{sub}</div>
                </div>""", unsafe_allow_html=True)
        st.markdown("<div style='margin-bottom:10px'></div>", unsafe_allow_html=True)


def render_forecast(df: pd.DataFrame, theme: str) -> None:
    forecast_result, ts, freq = forecast_revenue(df, periods_ahead=3)
    if not forecast_result or ts is None:
        st.info("Not enough date/revenue data for forecasting (need ≥ 3 periods).")
        return

    left, right = st.columns([1, 2])
    trend_icon = "↗" if forecast_result["trend"] == "growing" else "↘"
    trend_color = ACCENT_PRIMARY if forecast_result["trend"] == "growing" else DANGER_COLOR

    with left:
        tiles = [
            ("Next Forecast", f"₹{forecast_result['prediction']:,.0f}"),
            ("Model R² Score", f"{forecast_result['confidence']:.2f}"),
            (f"Trend ({freq})", f'<span style="color:{trend_color}">{trend_icon} {forecast_result["trend"].title()}</span>'),
        ]
        for label, val in tiles:
            st.markdown(f"""
            <div class="fc-tile">
              <div class="fc-label">{label}</div>
              <div class="fc-val">{val}</div>
            </div>""", unsafe_allow_html=True)

    with right:
        fc = forecast_result["forecast_df"].copy()
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=ts["date"], y=ts["revenue"], name="Historical",
            mode="lines", line=dict(color=ACCENT_PRIMARY, width=3),
            hovertemplate="<b>%{x|%b %Y}</b><br>Revenue: ₹%{y:,.0f}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=list(fc["date"]) + list(fc["date"])[::-1],
            y=list(fc["upper"]) + list(fc["lower"])[::-1],
            fill="toself", fillcolor="rgba(99,102,241,0.14)",
            line=dict(color="rgba(0,0,0,0)"), name="95% Band", showlegend=True,
        ))
        fig.add_trace(go.Scatter(
            x=fc["date"], y=fc["prediction"], name="Forecast",
            mode="lines+markers",
            line=dict(color=ACCENT_SECONDARY, width=3, dash="dash"),
            marker=dict(size=7, color=ACCENT_SECONDARY, symbol="diamond"),
            hovertemplate="<b>Forecast</b><br>₹%{y:,.0f}<extra></extra>",
        ))
        st.markdown('<div class="chart-shell">', unsafe_allow_html=True)
        st.plotly_chart(style_fig(fig, theme), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### 💬 Sample Queries")
        samples = [
            "Which region had the highest revenue in Q1?",
            "Show revenue trend over last 12 months.",
            "Compare profit by business unit.",
            "Show cities with supply delay risk = High.",
            "Top business unit by profit.",
        ]
        for s in samples:
            if st.button(s, key=f"side_{hash(s)}", use_container_width=True):
                st.session_state["question"] = s
        st.markdown("---")
        st.markdown("### 📁 Sample Dataset")
        for name in ["enterprise_ops.csv", "lemon_tree_operations.csv"]:
            if os.path.exists(name):
                with open(name, "rb") as f:
                    st.download_button(
                        f"⬇ {name}", data=f, file_name=name,
                        mime="text/csv", use_container_width=True, key=f"dl_{name}",
                    )


# ============================================================
# MAIN
# ============================================================

def _get_theme() -> str:
    try:
        params = st.experimental_get_query_params()
        q = params.get("theme", [None])[0]
        if q in ("dark", "light"):
            return q
    except Exception:
        pass
    return st.session_state.get("theme", "dark")


def main() -> None:
    st.set_page_config(
        page_title=APP_TITLE, page_icon="📊",
        layout="wide", initial_sidebar_state="expanded",
    )

    if "theme" not in st.session_state:
        st.session_state["theme"] = "light"
    if "question" not in st.session_state:
        st.session_state["question"] = ""
    if "question_input" not in st.session_state:
        st.session_state["question_input"] = st.session_state.get("question", "")

    theme = _get_theme()
    st.session_state["theme"] = theme

    inject_css(theme)
    render_nav(theme)
    render_sidebar()
    render_hero()

    uploaded = render_upload_zone()

    if uploaded is None:
        render_welcome_state()
        return

    if uploaded.size > MAX_FILE_SIZE_MB * 1024 * 1024:
        st.error(f"File too large — max is {MAX_FILE_SIZE_MB} MB.")
        return

    try:
        data_bytes = uploaded.getvalue()
        df, meta = load_dataset(data_bytes, uploaded.name)
    except Exception as exc:
        st.error(f"Failed to read CSV: {exc}")
        return

    missing = [c for c in REQUIRED_MIN_COLUMNS if c not in df.columns]
    if missing:
        st.error(f"Missing required columns: {missing}. Please include `date` and `revenue`.")
        return

    # Status bar
    ai_stat = f"🤖 Gemini ({_gemini_model_name})" if _gemini_model else "⚡ Deterministic"
    st.markdown(f"""
    <div class="status-bar">
      <div class="status-dot"></div>
      <span>{len(df):,} rows</span>
      <span class="status-sep">·</span>
      <span>{len(df.columns)} columns</span>
      <span class="status-sep">·</span>
      <span>Freq: {meta.get('frequency','N/A')}</span>
      <span class="status-sep">·</span>
      <span>{ai_stat}</span>
    </div>
    """, unsafe_allow_html=True)

    # Date filter
    date_min = pd.to_datetime(df["date"], errors="coerce").min() if "date" in df.columns else None
    date_max = pd.to_datetime(df["date"], errors="coerce").max() if "date" in df.columns else None
    if date_min is not None and date_max is not None and not pd.isna(date_min):
        d1, d2 = st.columns(2)
        with d1:
            start_date = st.date_input("From", value=date_min.date(), min_value=date_min.date(), max_value=date_max.date())
        with d2:
            end_date = st.date_input("To", value=date_max.date(), min_value=date_min.date(), max_value=date_max.date())
        filtered_df = df[(df["date"] >= pd.Timestamp(start_date)) & (df["date"] <= pd.Timestamp(end_date))].copy()
    else:
        filtered_df = df.copy()

    # KPIs
    render_kpis(filtered_df)

    # Data preview
    with st.expander("🔍 Dataset preview (first 10 rows)", expanded=False):
        st.dataframe(filtered_df.head(10), use_container_width=True)

    # Query interface
    render_section_header("ASK YOUR DATA")
    st.markdown("""
    <div class="query-highlight">
      <span class="query-highlight-dot"></span>
      <span>Magic Moment: ask one question, get exact insight + auto chart in seconds.</span>
    </div>
    """, unsafe_allow_html=True)
    quick_q = render_quick_chips(filtered_df)

    engine_options = ["Auto (Gemini + fallback)", "Gemini only", "Deterministic only"]
    if "query_engine_mode" not in st.session_state:
        st.session_state["query_engine_mode"] = engine_options[0]
    chosen_engine = st.radio(
        "Query engine",
        options=engine_options,
        horizontal=True,
        key="query_engine_mode",
        help="Choose how queries are interpreted.",
    )
    mode_map = {
        "Auto (Gemini + fallback)": "auto",
        "Gemini only": "gemini",
        "Deterministic only": "deterministic",
    }
    selected_mode = mode_map.get(chosen_engine, "auto")

    if selected_mode in {"auto", "gemini"} and _gemini_model is None:
        st.caption(f"Gemini unavailable: {_gemini_boot_error}")
    elif selected_mode in {"auto", "gemini"} and _gemini_model is not None:
        st.caption(f"Gemini ready: {_gemini_model_name}")

    render_voice_input(theme)

    # Keep text input synced when chips/voice update session state.
    if quick_q and quick_q != st.session_state.get("question_input", ""):
        st.session_state["question_input"] = quick_q

    question = st.text_input(
        "Ask a question",
        placeholder="e.g. Which region had the highest revenue in Q1?",
        label_visibility="collapsed",
        key="question_input",
    )

    if question:
        st.session_state["question"] = question
        t0 = time.perf_counter()
        result = parse_query(filtered_df, question, mode=selected_mode)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        render_answer(result, elapsed_ms)
        render_voice_output(result.get("answer", ""), theme)
        if result.get("llm_error"):
            st.caption(f"LLM note: {result['llm_error']}")

        if result.get("assumptions"):
            st.caption("Assumptions: " + " | ".join(str(x) for x in result["assumptions"]))

        if result.get("action_plan"):
            with st.expander("🔧 Interpreted action plan", expanded=False):
                st.json(result["action_plan"])

        fig = result.get("chart")
        if fig is not None:
            st.markdown('<div class="chart-shell">', unsafe_allow_html=True)
            st.plotly_chart(style_fig(fig, theme), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        table = result.get("table")
        if isinstance(table, pd.DataFrame) and not table.empty:
            st.dataframe(table.head(100), use_container_width=True)

        dc1, dc2, dc3 = st.columns(3)
        with dc1:
            if isinstance(table, pd.DataFrame) and not table.empty:
                st.download_button("⬇ Result CSV", data=table.to_csv(index=False).encode(),
                                   file_name="result.csv", mime="text/csv", use_container_width=True)
        with dc2:
            if fig is not None:
                try:
                    st.download_button("⬇ Chart PNG", data=fig.to_image(format="png", width=1280, height=720, scale=2),
                                       file_name="chart.png", mime="image/png", use_container_width=True)
                except Exception:
                    st.caption("Install `kaleido` for PNG export.")
        with dc3:
            insight_txt = f"INSIGHT\n{result.get('answer','')}\n\nEXPLANATION\n{result.get('explanation','')}"
            st.download_button("⬇ Insight TXT", data=insight_txt.encode(), file_name="insight.txt",
                               mime="text/plain", use_container_width=True)

    # Executive Briefing
    render_section_header("EXECUTIVE BRIEFING")
    render_exec_briefing(filtered_df)

    # Risk Radar
    render_section_header("RISK RADAR")
    render_risk_radar(filtered_df)

    # Forecast
    render_section_header("REVENUE FORECAST")
    render_forecast(filtered_df, theme)


if __name__ == "__main__":
    main()
