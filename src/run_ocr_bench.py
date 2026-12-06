"""Block A2 run: every card through the real OCR engine, one JSON line per attempt.

    nohup caffeinate -i python -u src/run_ocr_bench.py > .cache/run_ocr_bench.log 2>&1 &

Same rules and heat policy as run_asr_bench.py (25-min chunks, thermal check, no fixed pauses, AC only,
one retry on error, resume by task_id). session_id = 'a2'.
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime

import pandas as pd

import backends as be
from bench_env import power_state
from passport import write_passport
from paths import IMAGES_DIR, RUNS_DIR, TASKS_A2
from run_asr_bench import CHUNK_MIN, PAUSE_MIN, log, wait_until_ready
from run_benchmark import previous_logs

SESSION_ID = "a2"


def run_task(t):
    rec = {"request_id": uuid.uuid4().hex[:12], "task_id": t.task_id, "host": be.HOST,
           "ocr_engine": t.ocr_engine, "ocr_ms": None, "ocr_text": None, "total_ms": None, "error": None}
    rec.update(power_state())
    rec["ts_start"] = datetime.now().isoformat(timespec="milliseconds")
    t0 = time.perf_counter()
    try:
        rec["ocr_text"], rec["ocr_ms"] = be.ocr(t.ocr_engine, IMAGES_DIR / t.image_file)
    except be.StageError as exc:
        rec["error"] = str(exc)
    rec["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    rec["ts_end"] = datetime.now().isoformat(timespec="milliseconds")
    return rec


def main():
    tasks = pd.read_csv(TASKS_A2).sort_values("run_order")
    first = True
    while True:
        done = {r["task_id"] for r in previous_logs(SESSION_ID)}
        todo = tasks[~tasks.task_id.isin(done)]
        if todo.empty:
            break
        if not first and PAUSE_MIN:
            log(f"pause {PAUSE_MIN} min (heat policy)")
            time.sleep(PAUSE_MIN * 60)
        first = False
        state = wait_until_ready()
        out_path = RUNS_DIR / f"run_{datetime.now():%Y%m%d_%H%M}.jsonl"
        write_passport(SESSION_ID, out_path.name, state)
        for engine in ("tesseract", "easyocr"):  # load both engines before timing
            be.ocr(engine, IMAGES_DIR / tasks.image_file.iloc[0])
        log(f"{SESSION_ID}: {len(todo)} tasks left -> {out_path.name}")
        started = time.time()
        with out_path.open("a", encoding="utf-8") as f:
            for k, t in enumerate(todo.itertuples(), start=1):
                if (time.time() - started) / 60 > CHUNK_MIN:
                    break
                for attempt in (1, 2):
                    rec = run_task(t)
                    rec.update(attempt=attempt, is_retry=attempt == 2, session_id=SESSION_ID)
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    f.flush()
                    if rec["error"] is None:
                        break
                # the power state is read once per request inside run_task (and logged); a second
                # read here cost ~0.4 s per request, more than an OCR call itself
                if rec["power_source"] != "ac":
                    log("unplugged from AC: stopping this chunk")
                    break
                status = "ok" if rec["error"] is None else rec["error"][:60]
                print(f"[{k}/{len(todo)}] {t.task_id} {t.lang} {t.ocr_engine:9s} {t.distortion:4s} "
                      f"sev={t.severity:.2f} {rec['total_ms']:>6.0f} ms  {status}", flush=True)
    log("block A2 complete")


if __name__ == "__main__":
    main()
