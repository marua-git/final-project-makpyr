"""Block D run: every FLEURS clip through the real Whisper stage, one JSON line per attempt.

    nohup caffeinate -i python -u src/run_asr_bench.py > .cache/run_asr_bench.log 2>&1 &

Same rules as run_benchmark.py: nothing dropped or invented, one retry on error, AC power
only. Heat policy for ASR/OCR-only runs (agreed with the author 06.12.2026): no fixed pauses,
because there is no VLM load; before every 25-min chunk the run waits while macOS reports
thermal state serious/critical, and the state is logged with every request. Each chunk is a
new run file in data/raw/runs/ with session_id 'd1' and its own bench passport entry.
Resume: tasks already logged in 'd1' are skipped, so a stopped run is simply restarted.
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
from paths import AUDIO_DIR, RUNS_DIR, TASKS_FLEURS, TASKS_FLEURS_EXT
from run_benchmark import previous_logs

SESSION_ID = "d1"
CHUNK_MIN, PAUSE_MIN = 25, 0  # no fixed pause for ASR/OCR-only runs (see docstring)


def log(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}", flush=True)


def run_task(t):
    rec = {"request_id": uuid.uuid4().hex[:12], "task_id": t.task_id, "host": be.HOST,
           "asr_ms": None, "asr_text": None, "asr_lang_detected": None, "total_ms": None,
           "error": None}
    rec.update(power_state())
    rec["ts_start"] = datetime.now().isoformat(timespec="milliseconds")
    t0 = time.perf_counter()
    try:
        hint = t.lang if t.lang_hint == "given" else None
        rec["asr_text"], rec["asr_lang_detected"], rec["asr_ms"] = be.asr_detail(AUDIO_DIR / t.audio_file, hint)
    except be.StageError as exc:
        rec["error"] = str(exc)
    rec["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    rec["ts_end"] = datetime.now().isoformat(timespec="milliseconds")
    return rec


def wait_until_ready():
    while True:
        st = power_state()
        if st["power_source"] == "ac" and not st["low_power_mode"] and st["thermal_state"] in ("nominal", "fair"):
            return st
        log(f"bench not ready, waiting 5 min: {st}")
        time.sleep(300)


def main():
    # first build, then the extension (if built): run_order continues D0601+
    files = [f for f in (TASKS_FLEURS, TASKS_FLEURS_EXT) if f.exists()]
    tasks = pd.concat([pd.read_csv(f) for f in files], ignore_index=True).sort_values("run_order")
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
        # load Whisper weights before timing (as in run_benchmark.py: loading is not part of a request)
        be.asr_detail(AUDIO_DIR / tasks.audio_file.iloc[0])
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
                print(f"[{k}/{len(todo)}] {t.task_id} {t.lang} {t.lang_hint:5s} snr={t.snr:5s} "
                      f"{rec['total_ms']:>7.0f} ms  {status}", flush=True)
    log("block D complete")


if __name__ == "__main__":
    main()
