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
JUDGE_LABELS = RAW / "judge_manual_labels.csv"  # filled by hand by the author (raw data, never by code)
# Block D: real speech from Google FLEURS (CC BY 4.0), ASR only
FLEURS_DIR = RAW / "fleurs"              # downloaded archives (not in Git)
FLEURS_SOURCE = RAW / "fleurs_source.json"  # revision, URLs, sha256 of the downloads
TASKS_FLEURS = RAW / "tasks_fleurs.csv"
TASKS_FLEURS_EXT = RAW / "tasks_fleurs_ext.csv"  # the other common sentences, added later
FLEURS_AUDIO_DIR = AUDIO_DIR / "fleurs"
# Block A2: OCR-only cards with a random distortion strength (dose-response)
TASKS_A2 = RAW / "tasks_a2.csv"
A2_IMAGES_DIR = IMAGES_DIR / "a2"

# Processed outputs (written only by code)
PROFILE = PROC / "profile.csv"
REQUESTS_CLEAN = PROC / "requests_clean.csv"        # notebook part 2: cleaned log
REQUESTS_FEATURES = PROC / "requests_features.csv"  # notebook part 3: + catalogue, images, features
JUDGE_SAMPLE = PROC / "judge_check_sample.csv"     # answers for the manual check of the keyword judge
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
