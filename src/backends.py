"""One adapter for every service of the pipeline: ASR -> OCR -> VLM -> TTS.

Why one module: the same benchmark must later run on the Mac Mini; only HOST and the
service URLs change here, nothing in run_benchmark.py.
Every function returns (result, elapsed_ms) and raises StageError on failure, so the
runner can log the error instead of inventing a value.
"""

from __future__ import annotations

import base64
import os
import socket
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

import requests

HOST = os.environ.get("BENCH_HOST", socket.gethostname().split(".")[0])
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
STAGE_TIMEOUT_S = 30
WHISPER_REPO = "mlx-community/whisper-large-v3-turbo"
TESS_LANGS = "eng+rus+kaz"   # the device does not know the language in advance: one config for all
EASYOCR_LANGS = ["ru", "en"]  # EasyOCR has no Kazakh model; its Cyrillic model is the closest
# Short labels used in tasks.csv and the log -> model names in Ollama.
# Same Qwen2.5-VL-Instruct weights, Q4_K_M, in llama.cpp GGUF from ggml-org: the Homebrew Ollama build
# runs models through llama-server, which cannot load the Ollama-library 'qwen25vl' format.
VLM_MODELS = {
    "qwen2.5vl:7b": "hf.co/ggml-org/Qwen2.5-VL-7B-Instruct-GGUF:Q4_K_M",
    "qwen2.5vl:3b": "hf.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF:Q4_K_M",
}
TTS_VOICE = {"ru": "Milena", "en": "Samantha", "kz": "Milena"}  # no Kazakh voice on macOS

_easyocr_reader = None


class StageError(Exception):
    def __init__(self, stage: str, message: str, http_status: int | None = None):
        super().__init__(f"{stage}: {message}")
        self.stage, self.http_status = stage, http_status


def _timed(stage, fn, *args):
    """Run a local stage with the same 30 s budget as the HTTP stages."""
    # a fresh thread per call: a stage stuck after its timeout cannot block the next requests
    pool = ThreadPoolExecutor(max_workers=1)
    t0 = time.perf_counter()
    fut = pool.submit(fn, *args)
    try:
        out = fut.result(timeout=STAGE_TIMEOUT_S)
    except FutureTimeout:
        raise StageError(stage, f"timeout > {STAGE_TIMEOUT_S}s")
    except Exception as exc:  # keep the real message for the log
        raise StageError(stage, f"{type(exc).__name__}: {exc}")
    finally:
        pool.shutdown(wait=False)
    return out, round((time.perf_counter() - t0) * 1000, 1)


# ---------------------------------------------------------------- ASR
def asr(audio_path):
    import mlx_whisper

    def run():
        return mlx_whisper.transcribe(str(audio_path), path_or_hf_repo=WHISPER_REPO)["text"].strip()

    return _timed("asr", run)


# Whisper language codes; FLEURS calls Kazakh 'kk', the project calls it 'kz'
WHISPER_LANG = {"en": "en", "ru": "ru", "kz": "kk"}


def asr_detail(audio_path, language=None):
    """Block D: like asr(), but can be told the language and also returns the language Whisper used.

    language=None -> Whisper detects it itself (what Block C does); 'en'/'ru'/'kz' -> given by the app.
    """
    import mlx_whisper

    def run():
        out = mlx_whisper.transcribe(str(audio_path), path_or_hf_repo=WHISPER_REPO,
                                     language=WHISPER_LANG[language] if language else None)
        return out["text"].strip(), out.get("language")

    (text, detected), ms = _timed("asr", run)
    return text, detected, ms


# ---------------------------------------------------------------- OCR
def ocr(engine, image_path):
    if engine == "tesseract":
        import pytesseract
        from PIL import Image

        def run():
            return " ".join(pytesseract.image_to_string(Image.open(image_path), lang=TESS_LANGS).split())
    elif engine == "easyocr":
        def run():
            global _easyocr_reader
            if _easyocr_reader is None:
                import easyocr
                _easyocr_reader = easyocr.Reader(EASYOCR_LANGS, gpu=False, verbose=False)
            return " ".join(_easyocr_reader.readtext(str(image_path), detail=0, paragraph=True))
    else:
        raise ValueError(engine)
    return _timed("ocr", run)


def warm_up_local(sample_audio=None):
    """Load EasyOCR and Whisper weights once before timing.

    Why: on the device these models stay in memory; loading them is not part of a request.
    The VLM is NOT warmed up: its cold start is a real effect we measure (is_cold).
    """
    global _easyocr_reader
    import easyocr
    if _easyocr_reader is None:
        _easyocr_reader = easyocr.Reader(EASYOCR_LANGS, gpu=False, verbose=False)
    if sample_audio is not None:
        import mlx_whisper
        mlx_whisper.transcribe(str(sample_audio), path_or_hf_repo=WHISPER_REPO)


# ---------------------------------------------------------------- VLM (Ollama)
def loaded_models() -> set[str]:
    """Short labels of the models currently in memory; a model that is not loaded means a cold start."""
    try:
        names = {m["name"] for m in requests.get(f"{OLLAMA_URL}/api/ps", timeout=5).json().get("models", [])}
    except requests.RequestException:
        return set()
    return {label for label, full in VLM_MODELS.items() if full in names}


def vlm(model, system_prompt, question, image_path, history=None):
    """history: list of (user_text, assistant_text) from earlier turns, sent as plain chat turns."""
    img_b64 = base64.b64encode(open(image_path, "rb").read()).decode()
    messages = [{"role": "system", "content": system_prompt}]
    for q, a in history or []:
        messages += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    messages.append({"role": "user", "content": question, "images": [img_b64]})
    payload = {"model": VLM_MODELS[model], "messages": messages, "stream": False,
               "options": {"temperature": 0, "seed": 42, "num_predict": 96}}
    t0 = time.perf_counter()
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=STAGE_TIMEOUT_S)
    except requests.Timeout:
        raise StageError("vlm", f"timeout > {STAGE_TIMEOUT_S}s")
    except requests.RequestException as exc:
        raise StageError("vlm", f"{type(exc).__name__}: {exc}")
    ms = round((time.perf_counter() - t0) * 1000, 1)
    if r.status_code != 200:
        raise StageError("vlm", r.text[:200], http_status=r.status_code)
    j = r.json()
    return {
        "answer": j["message"]["content"].strip(),
        "prompt_tokens": j.get("prompt_eval_count"),
        "completion_tokens": j.get("eval_count"),
        "vlm_load_ms": round(j.get("load_duration", 0) / 1e6, 1),
        "http_status": r.status_code,
    }, ms


# ---------------------------------------------------------------- TTS
def tts(text, lang):
    """Synthesize the answer to a file (as the glasses would before playing it)."""
    def run():
        with tempfile.NamedTemporaryFile(suffix=".aiff") as f:
            subprocess.run(["say", "-v", TTS_VOICE.get(lang, "Samantha"), "-o", f.name, text or " "],
                           check=True, capture_output=True)
        return None

    return _timed("tts", run)
