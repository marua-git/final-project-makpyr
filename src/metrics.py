"""Quality metrics: CER, WER and keyword match. Own Levenshtein so every line can be explained."""

from __future__ import annotations

import re
import unicodedata


def normalize(text: str | None) -> str:
    """Lowercase, NFC, ё→е, drop punctuation, collapse spaces.

    Why: we score whether the words were read, not quotes, full stops or capital letters
    that a VLM adds or drops. Digits, % and the Kazakh letters are kept.
    """
    if text is None:
        return ""
    t = unicodedata.normalize("NFC", str(text)).lower().replace("ё", "е")
    t = re.sub(r"[^\w%\s]", " ", t)  # \w keeps letters of every alphabet and digits
    return re.sub(r"\s+", " ", t).strip()


def levenshtein(a, b) -> int:
    """Edit distance between two sequences (strings for CER, word lists for WER)."""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        cur = [i]
        for j, y in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def cer(reference: str, hypothesis: str | None) -> float:
    """Character error rate = edits / reference length (can be > 1 if the answer is long)."""
    ref, hyp = normalize(reference), normalize(hypothesis)
    return levenshtein(ref, hyp) / max(len(ref), 1)


def wer(reference: str, hypothesis: str | None) -> float:
    ref, hyp = normalize(reference).split(), normalize(hypothesis).split()
    return levenshtein(ref, hyp) / max(len(ref), 1)


def contains_any(answer: str | None, keywords) -> bool:
    """True if any keyword (already normalized stems) appears in the normalized answer."""
    ans = normalize(answer)
    return any(k in ans for k in keywords)


if __name__ == "__main__":
    assert cer("Көк шай", "Кок шай") == 1 / 7
    assert wer("what is written here", "what is written there") == 0.25
    assert normalize("Ёлка, «Ура»!") == "елка ура"
    print("metrics ok")
