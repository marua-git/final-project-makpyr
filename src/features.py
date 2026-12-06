"""Features for parts 3-5 of the notebook: quality metrics, NFR flags and features known before a request.

Correctness (target is_correct), one rule per kind of request:
- read_text (Block A): CER of the answer <= CER_OK. One wrong letter in a 20-letter phrase is
  still useful to a user, a wrong word usually is not; 0.10 sits between the two.
- what_is: the answer names the COCO category (synonym list in labels.py).
- count: the answer names the true number and no other number.
- purpose: the answer names a use of the object (labels.PURPOSE).
Block A2 (OCR only) uses the read_text rule on the OCR text. Block D (speech only) has no
is_correct; its quality is WER.
The keyword judge is an approximation: part 3 of the notebook checks it against the author's hand labels on a sample.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from labels import count_matches, hit, keywords, purpose_keywords
from metrics import cer, wer

CER_OK = 0.10
NFR01_MS, NFR02_MS, NFR07_CHARS = 2000, 5000, 120


def _pairwise(fn, ref: pd.Series, hyp: pd.Series, mask: pd.Series) -> pd.Series:
    """Apply a string metric where mask is True, NaN elsewhere (edit distance has no vector form)."""
    out = pd.Series(np.nan, index=ref.index)
    out[mask] = [fn(r, h) for r, h in zip(ref[mask], hyp[mask].fillna(""))]
    return out


def add_quality(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    ok = ~out["stage_failed"]
    read = out["query_type"].eq("read_text") & ok
    # text the user hears: the VLM answer, or the OCR text on the OCR-only path (Block A2)
    shown = out["answer_text"].where(out["answer_text"].notna(), out["ocr_text"])
    out["cer"] = _pairwise(cer, out["reference"], shown, read)
    out["wer"] = _pairwise(wer, out["reference"], shown, read)
    out["ocr_cer"] = _pairwise(cer, out["reference"], out["ocr_text"], read & out["ocr_text"].notna())

    # speech: Block C (question audio) and Block D (FLEURS sentence)
    spoken_ref = out["reference"].where(out["block"].eq("D"), out["question_text"])
    has_asr = out["asr_text"].notna()
    out["asr_wer"] = _pairwise(wer, spoken_ref, out["asr_text"], has_asr)
    out["asr_cer"] = _pairwise(cer, spoken_ref, out["asr_text"], has_asr)

    correct = pd.Series(pd.NA, index=out.index, dtype="boolean")
    correct[read] = out.loc[read, "cer"] <= CER_OK
    for qt, judge in (("what_is", lambda a, r: hit(a, keywords(r))),
                      ("purpose", lambda a, r: hit(a, purpose_keywords(r))),
                      ("count", lambda a, r: count_matches(a, int(r)))):
        m = out["query_type"].eq(qt) & ok
        correct[m] = [judge(a or "", r) for a, r in zip(out.loc[m, "answer_text"], out.loc[m, "reference"])]
    correct[out["stage_failed"] & out["block"].isin(["A", "A2", "B"])] = False  # no answer = wrong for the user
    out["is_correct"] = correct
    return out


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    # NFR flags (NaN where the stage did not run)
    out["within_nfr01"] = (out["ocr_ms"] <= NFR01_MS).where(out["ocr_ms"].notna()).astype("boolean")
    out["within_nfr02"] = (out["vlm_ms"] <= NFR02_MS).where(out["vlm_ms"].notna()).astype("boolean")
    out["within_nfr07"] = (out["answer_chars"] <= NFR07_CHARS).where(out["answer_chars"].notna()).astype("boolean")
    out["rtf"] = out["asr_ms"] / out["audio_ms"]  # real-time factor: < 1 means faster than speech

    # time
    out["hour"] = out["ts_start"].dt.hour
    out["run_minute"] = (out["ts_start"] - out.groupby("session_id", observed=True)["ts_start"].transform("min")).dt.total_seconds() / 60

    # known before the request is sent
    out["question_chars"] = out["question_text"].str.len()
    out["reference_chars"] = out["reference"].str.len().where(out["query_type"].eq("read_text"))
    out["has_history"] = out["context"].eq("with_history")
    out["is_followup"] = out["followup_of"].notna()
    out["is_cyrillic"] = out["lang"].isin(["ru", "kz"])
    # qcut: equal-count bins of the text length on the card (read_text) for EDA slices
    out["text_len_bin"] = pd.qcut(out["reference_chars"], 3, labels=["short", "medium", "long"])
    return out
