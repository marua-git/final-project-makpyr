"""Phase 3: run tasks through the real services and append one JSON line per attempt.

    python src/run_benchmark.py --pilot 30      # pilot: 30 tasks from whole units of every block
    python src/run_benchmark.py --session 1     # full run, planned session 1 (of 4)
    python src/run_benchmark.py --session 1 --max-minutes 25

Rules (CLAUDE_CODE_TASK.md, phase 3): nothing is dropped or invented. Timeouts and errors
are written as they are, a failed task gets exactly one retry with is_retry=true, and cold
starts stay in the log. The run stops if the laptop is not on AC power or Low Power Mode is on.
"""

from __future__ import annotations

import argparse
import json
import random
import time
import uuid
from datetime import datetime

import numpy as np
import pandas as pd

import backends as be
from bench_env import check_ready, power_state
from passport import write_passport
from paths import AUDIO_DIR, IMAGES_DIR, RUNS_DIR, SEED, TASKS
from texts import SYSTEM_PROMPT

random.seed(SEED)
np.random.seed(SEED)


def pick_pilot(tasks, n):
    """Whole units (a card, or a COCO session of 3 tasks) until n tasks: ~1/3 Block B, rest Block A."""
    units = tasks.drop_duplicates("unit")[["unit", "block"]].sample(frac=1, random_state=SEED)
    a_units = units[units.block == "A"].unit.tolist()
    b_units = units[units.block == "B"].unit.tolist()
    chosen, count = [], 0
    for u in b_units[:3]:  # 3 sessions x 3 tasks = 9 B tasks (incl. 3 with/without pairs)
        chosen.append(u)
        count += (tasks.unit == u).sum()
    for u in a_units:
        if count >= n:
            break
        chosen.append(u)
        count += (tasks.unit == u).sum()
    sel = tasks[tasks.unit.isin(chosen)].copy()
    sel["_u"] = sel.unit.map({u: k for k, u in enumerate(chosen)})
    sel["_w"] = sel.query_type.ne("what_is").astype(int)
    return sel.sort_values(["_u", "_w", "run_order"]).drop(columns=["_u", "_w"])


def previous_logs(session_id):
    """Records of earlier chunks of the same session (a session is split by heat pauses)."""
    recs = []
    for path in sorted(RUNS_DIR.glob("run_*.jsonl")):
        with path.open(encoding="utf-8") as f:
            recs += [r for r in map(json.loads, f) if r.get("session_id") == session_id]
    return recs


def run_task(t, history_store, last_use):
    """One attempt of one task. Returns the log record (dict)."""
    rec = {"request_id": uuid.uuid4().hex[:12], "task_id": t.task_id, "host": be.HOST,
           "model_vlm": t.model_vlm if t.network == "online" else None,
           "ocr_engine": t.ocr_engine if isinstance(t.ocr_engine, str) else None,
           "asr_ms": None, "ocr_ms": None, "vlm_ms": None, "tts_ms": None, "total_ms": None,
           "prompt_tokens": None, "completion_tokens": None, "asr_text": None, "ocr_text": None,
           "answer_text": None, "answer_chars": None, "http_status": None, "error": None,
           "vlm_load_ms": None, "model_loaded_before": None, "idle_before_s": None,
           "history_turns": 0, "same_image_as_prev": None}
    rec.update(power_state())
    model = rec["model_vlm"]
    if model:
        rec["model_loaded_before"] = model in be.loaded_models()
        prev = last_use.get(model)
        rec["idle_before_s"] = round(time.time() - prev, 1) if prev else None
    rec["ts_start"] = datetime.now().isoformat(timespec="milliseconds")
    t0 = time.perf_counter()
    try:
        question = t.question_text
        if t.asr_on:
            question, rec["asr_ms"] = be.asr(AUDIO_DIR / t.audio_file)
            rec["asr_text"] = question
        image = IMAGES_DIR / t.snapshot_file  # this request's own camera snapshot
        # each model's llama-server reuses its prompt cache if its previous call had the same image
        rec["same_image_as_prev"] = last_use.get(("image", model)) == str(image) if model else None
        if rec["ocr_engine"]:
            rec["ocr_text"], rec["ocr_ms"] = be.ocr(rec["ocr_engine"], image)
        if t.network == "online":
            history = []
            if t.context == "with_history":
                history = history_store.get(t.followup_of, [])  # FR-07/FR-08: earlier turn of the session
                rec["history_turns"] = len(history)
            try:
                out, rec["vlm_ms"] = be.vlm(model, SYSTEM_PROMPT, question, image, history)
            finally:
                last_use[model] = time.time()
                last_use[("image", model)] = str(image)
            rec.update({k: out[k] for k in ("prompt_tokens", "completion_tokens", "vlm_load_ms", "http_status")})
            answer = out["answer"]
            if t.query_type == "what_is":
                history_store[t.task_id] = [(question, answer)]
        else:
            answer = rec["ocr_text"] or ""  # FR-14 offline fallback: read the OCR text aloud
        rec["answer_text"], rec["answer_chars"] = answer, len(answer)
        _, rec["tts_ms"] = be.tts(answer, t.lang)
    except be.StageError as exc:
        rec["error"], rec["http_status"] = str(exc), exc.http_status or rec["http_status"]
    rec["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    rec["ts_end"] = datetime.now().isoformat(timespec="milliseconds")
    return rec


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pilot", type=int)
    g.add_argument("--session", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--max-minutes", type=float, default=30, help="stop after this many minutes (heat policy)")
    args = ap.parse_args()

    state = check_ready()
    tasks = pd.read_csv(TASKS)
    if args.pilot:
        todo, session_id = pick_pilot(tasks, args.pilot), "pilot"
    else:
        todo = tasks[tasks.session_plan == args.session].sort_values("run_order")
        session_id = f"s{args.session}"
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = RUNS_DIR / f"run_{stamp}.jsonl"
    write_passport(session_id, out_path.name, state)
    first_audio = tasks.loc[tasks.asr_on, "audio_file"].dropna()
    be.warm_up_local(AUDIO_DIR / first_audio.iloc[0] if len(first_audio) else None)
    print(f"{session_id}: {len(todo)} tasks -> {out_path.name}")

    # resume: skip tasks already logged in this session; restore base answers for with_history
    history_store, last_use = {}, {}
    done = previous_logs(session_id)
    q_of = tasks.set_index("task_id")["question_text"]
    for r in done:
        if r["error"] is None and r["answer_text"] is not None:
            history_store[r["task_id"]] = [(r["asr_text"] or q_of[r["task_id"]], r["answer_text"])]
    todo = todo[~todo.task_id.isin({r["task_id"] for r in done})]
    print(f"already logged in {session_id}: {len({r['task_id'] for r in done})} tasks")

    started = time.time()
    with out_path.open("a", encoding="utf-8") as f:
        prev_unit = None
        for k, t in enumerate(todo.itertuples(), start=1):
            # stop only between units, so a base question and its follow-ups stay in one chunk
            if t.unit != prev_unit and (time.time() - started) / 60 > args.max_minutes:
                print(f"time budget reached after {k - 1} tasks; pause, then rerun the same command")
                break
            prev_unit = t.unit
            if power_state()["power_source"] != "ac":
                print("unplugged from AC: stopping")
                break
            for attempt in (1, 2):
                rec = run_task(t, history_store, last_use)
                rec.update(attempt=attempt, is_retry=attempt == 2, session_id=session_id)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                if rec["error"] is None:
                    break
            status = "ok" if rec["error"] is None else rec["error"][:60]
            print(f"[{k}/{len(todo)}] {t.task_id} {t.block} {t.query_type:9s} {rec['total_ms']:>8.0f} ms  {status}")
    print("done:", out_path)


if __name__ == "__main__":
    main()
