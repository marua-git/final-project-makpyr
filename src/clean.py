"""Cleaning policy for the benchmark log (one row = one request = one attempt in the raw log).

Order of operations (fixed; part 2 of notebooks/final_project.ipynb and chapter 3 of the report follow it):
1. Column names -> snake_case.
2. Types: ts_* -> datetime, 0/1 flags -> boolean, labels -> category.
3. Duplicates: the same task_id can appear several times (a retry, or a pilot run that was
   later run again in its session). Keep the LAST SUCCESSFUL attempt; keep the count in n_attempts.
4. Missing values: a stage that does not apply to a request (no OCR in Block B, no VLM offline)
   stays NaN; a stage that failed gets stage_failed = True. Targets are never filled,
   latency is never imputed with a mean.
5. Latency outliers: Tukey IQR on total_ms inside each pipeline (the set of stages that ran,
   e.g. "ocr+vlm+tts") -> flag latency_outlier, nothing is dropped. Cold start -> is_cold.
6. Inconsistent labels -> one dictionary (LABELS): languages, engines, model names.

Raw files are only read. The result goes to data/processed/requests_clean.csv (notebook part 2);
the merge with the task catalogues and images is a transformation step (notebook part 3, merge_catalogue).
"""

from __future__ import annotations

import re

import pandas as pd

from paths import IMAGES_META, RUNS_DIR, TASKS, TASKS_A2, TASKS_FLEURS, TASKS_FLEURS_EXT

# ---------------------------------------------------------------- loading
def load_log() -> pd.DataFrame:
    """All run files, one row per attempt; `file` keeps where each row came from."""
    parts = [pd.read_json(p, lines=True, dtype=False).assign(file=p.name) for p in sorted(RUNS_DIR.glob("run_*.jsonl"))]
    return pd.concat(parts, ignore_index=True)


def load_tasks() -> pd.DataFrame:
    """All task catalogues in one table, one row per task: Blocks A-C, Block A2, Block D (+ extension)."""
    files = [f for f in (TASKS, TASKS_A2, TASKS_FLEURS, TASKS_FLEURS_EXT) if f.exists()]
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def load_images() -> pd.DataFrame:
    return pd.read_excel(IMAGES_META, sheet_name="images")


# ---------------------------------------------------------------- step 1
def to_snake_case(df: pd.DataFrame) -> pd.DataFrame:
    def snake(name):
        name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(name))
        return re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower()
    return df.rename(columns=snake)


# ---------------------------------------------------------------- step 2
BOOL_COLS = ["model_loaded_before", "same_image_as_prev", "low_power_mode", "is_retry"]
CATEGORY_COLS = ["host", "model_vlm", "ocr_engine", "power_source", "thermal_state", "session_id"]


def fix_types(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in ("ts_start", "ts_end"):
        out[c] = pd.to_datetime(out[c])
    for c in BOOL_COLS:  # JSON true/false/null arrives as 1.0/0.0/NaN; 'boolean' keeps the NaN
        if c in out:
            out[c] = out[c].astype("boolean")
    if "http_status" in out:
        out["http_status"] = out["http_status"].astype("Int64")
    if "error" in out:  # all-NaN column is read as float; it holds text when a stage fails
        out["error"] = out["error"].astype("string")
    for c in CATEGORY_COLS:
        if c in out:
            out[c] = out[c].astype("category")
    return out


# ---------------------------------------------------------------- step 3
def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    out = df.sort_values("ts_start").copy()
    out["n_attempts"] = out.groupby("task_id")["task_id"].transform("size")
    out["ran_in_pilot"] = out.groupby("task_id")["session_id"].transform(lambda s: (s == "pilot").any())
    out["_ok"] = out["error"].isna()
    # last successful attempt; if every attempt failed, the last attempt (the failure is the data)
    out = out.sort_values(["task_id", "_ok", "ts_start"]).groupby("task_id").tail(1)
    return out.drop(columns="_ok").sort_values("ts_start").reset_index(drop=True)


# ---------------------------------------------------------------- step 4
STAGES = ["asr", "ocr", "vlm", "tts"]


def flag_missing(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["stage_failed"] = out["error"].notna()
    out["failed_stage"] = out["error"].str.split(":").str[0]  # StageError text starts with the stage
    for s in STAGES:  # applied = the stage ran (its time is known) or it is the one that failed
        col = f"{s}_ms"
        if col in out:
            out[f"{s}_applied"] = out[col].notna() | (out["failed_stage"] == s)
    return out


# ---------------------------------------------------------------- step 5
def flag_outliers(df: pd.DataFrame, k: float = 1.5) -> pd.DataFrame:
    """Tukey IQR on total_ms inside each pipeline: an OCR-only request and a VLM request have
    different 'normal' times, so one global fence would flag every VLM call as an outlier."""
    out = df.copy()
    applied = out[[f"{s}_applied" for s in STAGES if f"{s}_applied" in out]]
    out["pipeline"] = applied.apply(lambda r: "+".join(c[:-8] for c, v in r.items() if v), axis=1)
    g = out.groupby("pipeline")["total_ms"]
    q1, q3 = g.transform(lambda s: s.quantile(0.25)), g.transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    out["latency_outlier"] = (out["total_ms"] < q1 - k * iqr) | (out["total_ms"] > q3 + k * iqr)
    out["is_cold"] = out["model_loaded_before"].eq(False).astype("boolean")  # VLM was not in memory
    out.loc[out["model_loaded_before"].isna(), "is_cold"] = pd.NA  # no VLM in this request
    return out


# ---------------------------------------------------------------- step 6
LABELS = {
    # Whisper answers 'kk' for Kazakh, FLEURS folders say 'kk_kz', the project says 'kz'
    "lang": {"kk": "kz", "kk_kz": "kz", "ru_ru": "ru", "en_us": "en"},
    "asr_lang_detected": {"kk": "kz"},
    "ocr_engine": {"Tesseract": "tesseract", "EasyOCR": "easyocr"},
    "model_vlm": {"hf.co/ggml-org/Qwen2.5-VL-7B-Instruct-GGUF:Q4_K_M": "qwen2.5vl:7b",
                  "hf.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF:Q4_K_M": "qwen2.5vl:3b"},
}


def unify_labels(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col, mapping in LABELS.items():
        if col in out:
            s = out[col].astype("string").str.strip()
            out[col] = s.replace(mapping)
    return out


# ---------------------------------------------------------------- whole pipeline
def merge_catalogue(log: pd.DataFrame, tasks: pd.DataFrame, images: pd.DataFrame) -> pd.DataFrame:
    """Many log rows -> one task -> one image. The row count must not change."""
    n = len(log)
    # model_vlm / ocr_engine exist in both; the log holds what really ran (no VLM when offline)
    tasks = tasks.drop(columns=["model_vlm", "ocr_engine"], errors="ignore")
    out = log.merge(unify_labels(tasks), on="task_id", how="left", validate="many_to_one")
    out = out.merge(images.add_prefix("img_").rename(columns={"img_image_id": "image_id"}),
                    on="image_id", how="left", validate="many_to_one")
    assert len(out) == n, "merge changed the number of rows"
    return out


def clean(log: pd.DataFrame) -> pd.DataFrame:
    """Steps 1-6 in the fixed order."""
    df = to_snake_case(log)
    df = fix_types(df)
    df = deduplicate(df)
    df = flag_missing(df)
    df = flag_outliers(df)
    df = unify_labels(df)
    return df


def before_after(raw: pd.DataFrame, clean_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, d in (("raw log", raw), ("clean", clean_df)):
        rows.append({"table": name, "rows": len(d), "columns": d.shape[1],
                     "unique_task_id": d["task_id"].nunique(),
                     "duplicate_task_id_rows": int(d["task_id"].duplicated().sum()),
                     "missing_share_total_ms": round(d["total_ms"].isna().mean(), 4),
                     "missing_share_all_cells": round(d.isna().to_numpy().mean(), 4)})
    return pd.DataFrame(rows)


def read_clean(path=None) -> pd.DataFrame:
    """Read requests_clean.csv back with its types (CSV keeps no dtypes: booleans come back as text)."""
    from paths import REQUESTS_CLEAN
    df = pd.read_csv(path or REQUESTS_CLEAN, low_memory=False)
    for c in ("ts_start", "ts_end"):
        df[c] = pd.to_datetime(df[c])
    flags = BOOL_COLS + ["ran_in_pilot", "stage_failed", "latency_outlier", "is_cold"]
    for c in df.columns:
        if c in flags or c.endswith("_applied"):
            df[c] = df[c].map({True: True, False: False, "True": True, "False": False}).astype("boolean")
    return df
