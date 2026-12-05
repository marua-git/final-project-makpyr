"""Bench passport: hardware, versions of every model and engine, power state, per run.

data/raw/bench_passport.json holds a list: one entry per run file (pilot and each session chunk).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import requests

import backends as be
from bench_env import hardware
from paths import BENCH_PASSPORT

TESSDATA = Path("/opt/homebrew/share/tessdata")
PACKAGES = ["pandas", "numpy", "pillow", "requests", "pytesseract", "easyocr", "torch",
            "mlx", "mlx-whisper", "openpyxl", "scipy", "statsmodels", "scikit-learn"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def versions() -> dict:
    tags = requests.get(f"{be.OLLAMA_URL}/api/tags", timeout=10).json()["models"]
    ollama_v = requests.get(f"{be.OLLAMA_URL}/api/version", timeout=10).json()["version"]
    tess_v = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    return {
        "ollama": ollama_v,
        "vlm_models": {m["name"]: {"digest": m["digest"], "size_bytes": m["size"],
                                   "quantization": m.get("details", {}).get("quantization_level"),
                                   "parameter_size": m.get("details", {}).get("parameter_size")}
                       for m in tags},
        "tesseract": tess_v,
        "tesseract_langs": be.TESS_LANGS,
        "tessdata_sha256": {p.name: _sha256(p) for p in sorted(TESSDATA.glob("*.traineddata"))},
        "easyocr_langs": be.EASYOCR_LANGS,
        "whisper_repo": be.WHISPER_REPO,
        "tts": "macOS say, voices " + json.dumps(be.TTS_VOICE),
        "stage_timeout_s": be.STAGE_TIMEOUT_S,
        "python_packages": {p: version(p) for p in PACKAGES},
    }


def write_passport(session_id: str, run_file: str, power: dict) -> None:
    entries = json.loads(BENCH_PASSPORT.read_text()) if BENCH_PASSPORT.exists() else []
    entries.append({
        "session_id": session_id, "run_file": run_file, "host": be.HOST,
        "started": datetime.now().isoformat(timespec="seconds"),
        "hardware": hardware(), "power_at_start": power, "versions": versions(),
    })
    BENCH_PASSPORT.write_text(json.dumps(entries, ensure_ascii=False, indent=2))
