"""Unattended driver: runs sessions 1-4 in 25-minute chunks with pauses (heat policy).

    nohup caffeinate -i python src/run_sessions.py > .cache/run_sessions.log 2>&1 &

Each chunk is a normal `run_benchmark.py --session N --max-minutes 25` call, so the log format
and the resume logic are exactly the same as when a chunk is started by hand.
Pauses: 10 min between chunks, 45 min between sessions (sessions land at different hours).
Before a chunk: wait while macOS reports thermal state serious/critical; start Ollama if it is down.
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime

import pandas as pd
import requests

import backends as be
from bench_env import power_state
from paths import ROOT, TASKS
from run_benchmark import previous_logs

CHUNK_MIN, PAUSE_MIN, SESSION_GAP_MIN = 25, 10, 45
PY = sys.executable


def log(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}", flush=True)


def remaining(session: int) -> int:
    tasks = pd.read_csv(TASKS)
    planned = set(tasks.loc[tasks.session_plan == session, "task_id"])
    done = {r["task_id"] for r in previous_logs(f"s{session}")}
    return len(planned - done)


def ensure_ollama():
    try:
        requests.get(f"{be.OLLAMA_URL}/api/version", timeout=5)
    except requests.RequestException:
        log("Ollama is down: starting `ollama serve`")
        out = open(ROOT / ".cache" / "ollama_serve.log", "a")
        subprocess.Popen(["ollama", "serve"], stdout=out, stderr=out, start_new_session=True)
        time.sleep(15)


def wait_until_ready():
    while True:
        st = power_state()
        if st["power_source"] == "ac" and not st["low_power_mode"] and st["thermal_state"] in ("nominal", "fair"):
            return
        log(f"waiting 5 min: {st}")
        time.sleep(300)


def main():
    (ROOT / ".cache").mkdir(exist_ok=True)
    # do not start while a chunk launched by hand is still running
    waited = False
    while subprocess.run(["pgrep", "-f", "run_benchmark.py"], capture_output=True).returncode == 0:
        log("a run_benchmark.py chunk is still running; waiting 1 min")
        waited = True
        time.sleep(60)
    for session in (1, 2, 3, 4):
        first_chunk = not waited  # after a chunk started by hand, also pause first
        waited = False
        while (left := remaining(session)) > 0:
            if not first_chunk:
                log(f"pause {PAUSE_MIN} min (heat policy)")
                time.sleep(PAUSE_MIN * 60)
            first_chunk = False
            wait_until_ready()
            ensure_ollama()
            log(f"session {session}: {left} tasks left, starting a {CHUNK_MIN}-min chunk")
            rc = subprocess.run([PY, "-W", "ignore", str(ROOT / "src" / "run_benchmark.py"),
                                 "--session", str(session), "--max-minutes", str(CHUNK_MIN)]).returncode
            log(f"chunk finished, exit code {rc}")
            if rc != 0:  # e.g. bench not ready; wait and retry instead of looping fast
                time.sleep(300)
        log(f"session {session} complete")
        if session < 4:
            log(f"gap {SESSION_GAP_MIN} min before the next session")
            time.sleep(SESSION_GAP_MIN * 60)
    log("all sessions complete")


if __name__ == "__main__":
    main()
