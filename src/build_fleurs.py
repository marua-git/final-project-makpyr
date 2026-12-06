"""Block D: real human speech from Google FLEURS (CC BY 4.0) for the ASR stage only.

Run once, after the download (see README):
    python src/build_fleurs.py            # 100 sentences -> data/raw/tasks_fleurs.csv (D0001-D0600)
    python src/build_fleurs.py --extend   # all other common sentences -> tasks_fleurs_ext.csv
Reads data/raw/fleurs/<lang>/test.tsv + test.tar.gz, writes the task file,
data/raw/audio/fleurs/*.wav and data/raw/fleurs_source.json.
The extension is a separate file because the first 600 tasks had already been run when the
data set was enlarged: their task ids and clips must stay exactly as they were.

Why FLEURS: Block C uses synthetic macOS voices and has no Kazakh. FLEURS has volunteers
reading the SAME sentences in en, ru and kk, so a language effect is not mixed with content.
Design (seed 42):
  - 100 sentence ids that exist in all three languages, one recording per language (<= 20 s);
  - each sentence gets one SNR level (25 per level) and one noise type, the same in every
    language; the noise bank and the SNR formula are the ones of Block C;
  - every clip is transcribed twice: lang_hint = auto (Whisper detects, as in Block C)
    and given (the app passes the user's language).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tarfile
from datetime import date

import numpy as np
import pandas as pd

from build_tasks import NOISE_TYPES, SNR_LEVELS, _read_wav, _write_wav, build_noise_bank, rng
from paths import FLEURS_AUDIO_DIR, FLEURS_DIR, FLEURS_SOURCE, SEED, TASKS_FLEURS, TASKS_FLEURS_EXT

RNG_FLEURS = rng(6)  # a new stage number: Blocks A-C draws stay exactly as they were
RNG_FLEURS_EXT = rng(7)  # the extension has its own stream, so the first 100 sentences do not move
REVISION = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"  # google/fleurs on Hugging Face
URL = "https://huggingface.co/datasets/google/fleurs/resolve/" + REVISION + "/data/{lang}/{file}"
FLEURS_LANG = {"en": "en_us", "ru": "ru_ru", "kz": "kk_kz"}
N_SENTENCES = 100
MAX_SECONDS = 20  # Whisper reads 30 s windows; long clips would also hit the 30 s stage timeout
TSV_COLS = ["fleurs_id", "fleurs_file", "raw_text", "norm_text", "chars", "num_samples", "gender"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_tsv(lang):
    df = pd.read_csv(FLEURS_DIR / FLEURS_LANG[lang] / "test.tsv", sep="\t", header=None,
                     names=TSV_COLS, quoting=3, dtype={"fleurs_id": int})
    df["seconds"] = df.num_samples / 16000
    return df[df.seconds <= MAX_SECONDS]


def pick_clips(R, exclude=()):
    """exclude: sentence ids already used (first build); None of them is picked again."""
    tsv = {lang: load_tsv(lang) for lang in FLEURS_LANG}
    common = sorted(set.intersection(*(set(d.fleurs_id) for d in tsv.values())))
    pool = [i for i in common if i not in set(exclude)]
    n = N_SENTENCES if not exclude else len(pool) // len(SNR_LEVELS) * len(SNR_LEVELS)
    ids = sorted(R.choice(pool, size=n, replace=False).tolist())
    snr = R.permutation(np.repeat(SNR_LEVELS, n // len(SNR_LEVELS)))
    noise = R.choice(NOISE_TYPES, size=n)
    rows = []
    for k, sid in enumerate(ids):
        for lang, d in tsv.items():
            cand = d[d.fleurs_id == sid].sort_values("fleurs_file")
            r = cand.iloc[int(R.integers(len(cand)))]  # one speaker per sentence and language
            rows.append({"fleurs_id": sid, "lang": lang, "fleurs_file": r.fleurs_file,
                         "reference": r.raw_text, "gender": r.gender, "seconds": r.seconds,
                         "snr": str(snr[k]), "noise_type": str(noise[k]) if snr[k] != "clean" else None})
    return pd.DataFrame(rows), len(common)


def extract_and_mix(clips, bank, R):
    FLEURS_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    clips["audio_file"] = None
    for lang, part in clips.groupby("lang"):
        wanted = dict(zip(part.fleurs_file, part.index))
        with tarfile.open(FLEURS_DIR / FLEURS_LANG[lang] / "test.tar.gz") as tar:
            for m in tar:  # one pass over the archive, pick only the chosen files
                name = m.name.rsplit("/", 1)[-1]
                if name not in wanted:
                    continue
                i = wanted[name]
                dest = FLEURS_AUDIO_DIR / f"{lang}_{clips.at[i, 'fleurs_id']}.wav"
                tmp = FLEURS_AUDIO_DIR / "_tmp.wav"
                tmp.write_bytes(tar.extractfile(m).read())
                # FLEURS wav is 32-bit float; convert to 16 kHz mono int16, the format of Block C
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-ar", "16000",
                                "-ac", "1", "-c:a", "pcm_s16le", str(dest)], check=True)
                tmp.unlink()
                speech = _read_wav(dest)
                if clips.at[i, "snr"] != "clean":
                    noise = bank[clips.at[i, "noise_type"]]
                    start = int(R.integers(0, len(noise) - len(speech)))
                    seg = noise[start:start + len(speech)]
                    p_s, p_n = np.mean(speech ** 2), np.mean(seg ** 2)
                    seg = seg * np.sqrt(p_s / (p_n * 10 ** (int(clips.at[i, "snr"]) / 10)))
                    _write_wav(dest, speech + seg)
                clips.at[i, "audio_file"] = f"fleurs/{dest.name}"  # relative to data/raw/audio/
                clips.at[i, "audio_ms"] = round(len(speech) / 16000 * 1000)
    assert clips.audio_file.notna().all(), "some chosen clips were not found in the archives"
    return clips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extend", action="store_true", help="add the other common sentences as D0601+")
    args = ap.parse_args()
    for code in FLEURS_LANG.values():  # the archives are downloaded by hand (README)
        assert (FLEURS_DIR / code / "test.tar.gz").exists(), f"download {code} first (README)"
    if args.extend:
        first = pd.read_csv(TASKS_FLEURS)
        R, out_path, start_id = RNG_FLEURS_EXT, TASKS_FLEURS_EXT, len(first) + 1
        clips, n_common = pick_clips(R, exclude=set(first.fleurs_id))
    else:
        R, out_path, start_id = RNG_FLEURS, TASKS_FLEURS, 1
        clips, n_common = pick_clips(R)
    clips = extract_and_mix(clips, build_noise_bank(), R)

    tasks = pd.concat([clips.assign(lang_hint="auto"), clips.assign(lang_hint="given")], ignore_index=True)
    tasks = tasks.sample(frac=1, random_state=SEED).reset_index(drop=True)  # random run order
    tasks["task_id"] = [f"D{k:04d}" for k in range(start_id, start_id + len(tasks))]
    tasks["run_order"] = range(start_id, start_id + len(tasks))
    tasks = tasks.assign(block="D", query_type="asr", asr_on=True, network="offline",
                         unit=tasks.lang + "_" + tasks.fleurs_id.astype(str), session_plan="d1")
    cols = ["task_id", "block", "query_type", "lang", "reference", "asr_on", "snr", "noise_type",
            "lang_hint", "audio_file", "audio_ms", "fleurs_id", "fleurs_file", "gender", "network",
            "unit", "session_plan", "run_order"]
    tasks[cols].to_csv(out_path, index=False)

    source = json.loads(FLEURS_SOURCE.read_text()) if args.extend else {}
    source.update({"dataset": "google/fleurs", "license": "CC BY 4.0", "revision": REVISION,
                   "split": "test", "sentences_in_all_3_langs_le_20s": n_common,
                   "files": {f"{code}/{f}": {"url": URL.format(lang=code, file=("audio/" if f.endswith("gz") else "") + f),
                                             "sha256": sha256(FLEURS_DIR / code / f)}
                             for code in FLEURS_LANG.values() for f in ("test.tsv", "test.tar.gz")}})
    key = "extension" if args.extend else "first_build"
    source[key] = {"date": str(date.today()), "file": out_path.name, "sentences": int(clips.fleurs_id.nunique()),
                   "tasks": len(tasks)}
    FLEURS_SOURCE.write_text(json.dumps(source, indent=2, ensure_ascii=False))

    assert tasks.task_id.is_unique
    assert tasks.groupby("fleurs_id").snr.nunique().eq(1).all()  # same SNR in every language
    print(tasks.groupby(["lang", "snr"]).size().unstack())
    print(f"common sentences: {n_common}; tasks: {len(tasks)} -> {out_path}")


if __name__ == "__main__":
    main()
