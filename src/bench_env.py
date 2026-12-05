"""State of the test bench: power source, Low Power Mode, thermal state, versions.

Why: the MacBook Air has no fan, so heat and power settings can slow the models.
We record them on every request (as features) and refuse to run on battery.
"""

from __future__ import annotations

import json
import platform
import re
import subprocess
from datetime import datetime

from paths import ROOT

THERMAL_SRC = ROOT / "tools" / "thermal_state.swift"
THERMAL_BIN = ROOT / ".cache" / "thermal_state"
THERMAL_NAMES = {0: "nominal", 1: "fair", 2: "serious", 3: "critical"}


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()


def _thermal_helper() -> tuple[str, int]:
    """(thermal state name, low power mode 0/1) from the compiled Swift helper."""
    if not THERMAL_BIN.exists():
        THERMAL_BIN.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", str(THERMAL_SRC), "-o", str(THERMAL_BIN)], check=True)
    state, lpm = _run([str(THERMAL_BIN)]).split()
    return THERMAL_NAMES.get(int(state), state), int(lpm)


def power_state() -> dict:
    """Snapshot taken before every request (fast: ~20 ms)."""
    batt = _run(["pmset", "-g", "batt"])
    source = re.search(r"drawing from '([^']+)'", batt)
    level = re.search(r"(\d+)%", batt)
    therm = _run(["pmset", "-g", "therm"])
    # pmset prints only "Note: No ... recorded" lines when nothing happened
    therm_note = "none" if "No thermal warning level" in therm else therm.replace("\n", " | ")
    thermal, lpm = _thermal_helper()
    return {
        "power_source": "ac" if source and "AC" in source.group(1) else "battery",
        "battery_pct": int(level.group(1)) if level else None,
        "low_power_mode": lpm,
        "thermal_state": thermal,
        "pmset_therm": therm_note,
    }


def check_ready() -> dict:
    """Stop the benchmark unless the bench follows the run policy (AC power, no Low Power Mode)."""
    state = power_state()
    problems = []
    if state["power_source"] != "ac":
        problems.append("not on AC power")
    if state["low_power_mode"]:
        problems.append("Low Power Mode is on")
    if problems:
        raise SystemExit("Bench not ready: " + ", ".join(problems) + ". Plug in / switch off and retry.")
    return state


def hardware() -> dict:
    hw = _run(["system_profiler", "SPHardwareDataType"])

    def field(name):
        m = re.search(rf"{name}:\s*(.+)", hw)
        return m.group(1).strip() if m else None

    return {
        "model_name": field("Model Name"),
        "model_identifier": field("Model Identifier"),
        "chip": field("Chip"),
        "cores": field("Total Number of Cores"),
        "memory": field("Memory"),
        "macos": platform.mac_ver()[0],
        "python": platform.python_version(),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    print(json.dumps({"power": power_state(), "hardware": hardware()}, ensure_ascii=False, indent=2))
