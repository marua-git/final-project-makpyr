"""Project paths that work on any machine (Lecture 12): everything is relative to the repo root."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
NOTEBOOKS = ROOT / "notebooks"

# Raw inputs (never modified after collection)
TASKS = RAW / "tasks.csv"
IMAGES_META = RAW / "images.xlsx"
IMAGES_DIR = RAW / "images"
AUDIO_DIR = RAW / "audio"
RUNS_DIR = RAW / "runs"
BENCH_PASSPORT = RAW / "bench_passport.json"

# Processed outputs (written only by code)
PROFILE = PROC / "profile.csv"
REQUESTS_CLEAN = PROC / "requests_clean.csv"
QUALITY = PROC / "quality.csv"
INSIGHTS = PROC / "insights.csv"
REGRESSION_COEFS = PROC / "regression_coefs.csv"
CLASSIFICATION_METRICS = PROC / "classification_metrics.csv"
CONFUSION = PROC / "confusion_matrix.csv"
SUMMARY_MD = REPORTS / "summary.md"

SEED = 42


def ensure_output_dirs() -> None:
    for d in (PROC, FIGURES, RUNS_DIR, IMAGES_DIR, AUDIO_DIR):
        d.mkdir(parents=True, exist_ok=True)
