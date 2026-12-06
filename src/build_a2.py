"""Block A2: OCR-only text cards with a random distortion STRENGTH (dose-response).

Run once:  python src/build_a2.py
Writes data/raw/tasks_a2.csv and data/raw/images/a2/*.png.

Why: Block A has 4 fixed distortion levels in a narrow range, so it says "blur hurts", not
"how much blur breaks OCR". A2 draws the strength from a wide range, so CER can be modelled
as a curve of severity. Only the OCR stage runs (no VLM, no TTS): it is cheap, and it is the
offline path of the glasses (FR-14).
Design (seed 42): 24 phrases x 3 languages x 3 font sizes = 216 combinations, 5 new cards each
(1080 cards); every card gets one distortion (blur, dark or tilt; 360 each) with a uniform
random strength; every card is read by Tesseract and EasyOCR -> 2160 tasks.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from PIL import Image, ImageEnhance, ImageFilter

from build_tasks import FONT_SIZES, render_card, rng
from paths import A2_IMAGES_DIR, SEED, TASKS_A2
from texts import phrase_table

RNG_A2 = rng(8)  # own stage number: no other block's draws move
CARDS_PER_COMBO = 5
KINDS = ["blur", "dark", "tilt"]
# strength ranges, from barely visible to unreadable for a human; severity rescales each to 0..1
BLUR_MAX_PX = 4.0         # Gaussian blur radius
DARK_MIN, DARK_MAX = 0.05, 0.60  # brightness factor (1 = original)
TILT_MAX_DEG = 35.0


def distort_strength(img, kind, R):
    """Returns (image, raw parameter, severity 0..1)."""
    if kind == "blur":
        r = round(float(R.uniform(0, BLUR_MAX_PX)), 2)
        return img.filter(ImageFilter.GaussianBlur(r)), r, r / BLUR_MAX_PX
    if kind == "dark":  # low light: less brightness plus sensor noise, as in Block A
        f = round(float(R.uniform(DARK_MIN, DARK_MAX)), 3)
        arr = np.asarray(ImageEnhance.Brightness(img).enhance(f), dtype=np.float32)
        arr = arr + R.normal(0, 8, arr.shape)
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), f, (DARK_MAX - f) / (DARK_MAX - DARK_MIN)
    if kind == "tilt":
        a = round(float(R.uniform(0, TILT_MAX_DEG) * R.choice([-1, 1])), 1)
        bg = img.getpixel((5, 5))
        return img.rotate(a, resample=Image.BICUBIC, expand=False, fillcolor=bg), a, abs(a) / TILT_MAX_DEG
    raise ValueError(kind)


def main():
    A2_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    phrases = pd.DataFrame(phrase_table())
    combos = [(p, size) for p in phrases.itertuples() for size in FONT_SIZES]  # 24 texts x 3 langs x 3 sizes
    n_cards = len(combos) * CARDS_PER_COMBO
    kinds = RNG_A2.permutation(np.repeat(KINDS, n_cards // len(KINDS)))
    cards, k = [], 0
    for p, size in combos:
        for j in range(1, CARDS_PER_COMBO + 1):
            img, param, sev = distort_strength(render_card(p.text, p.kind, FONT_SIZES[size]), kinds[k], RNG_A2)
            image_id = f"A2_{p.lang}_{p.text_id}_{size}_{j}"
            img.save(A2_IMAGES_DIR / f"{image_id}.png")
            cards.append({"image_id": image_id, "lang": p.lang, "reference": p.text, "text_id": p.text_id,
                          "card_kind": p.kind, "font_size": size, "font_px": FONT_SIZES[size],
                          "distortion": kinds[k], "distortion_param": param, "severity": round(sev, 4),
                          "image_file": f"a2/{image_id}.png"})
            k += 1
    cards = pd.DataFrame(cards)
    tasks = pd.concat([cards.assign(ocr_engine=e) for e in ("tesseract", "easyocr")], ignore_index=True)
    tasks = tasks.sample(frac=1, random_state=SEED).reset_index(drop=True)  # random run order
    tasks["task_id"] = [f"A2_{i:04d}" for i in range(1, len(tasks) + 1)]
    tasks["run_order"] = range(1, len(tasks) + 1)
    tasks = tasks.assign(block="A2", query_type="read_text", network="offline", asr_on=False,
                         context="none", unit=tasks.image_id, session_plan="a2")
    cols = ["task_id", "block", "image_id", "query_type", "lang", "reference", "ocr_engine", "network",
            "asr_on", "context", "distortion", "distortion_param", "severity", "font_size", "font_px",
            "card_kind", "text_id", "image_file", "unit", "session_plan", "run_order"]
    tasks[cols].to_csv(TASKS_A2, index=False)

    assert tasks.task_id.is_unique and len(tasks) == 2 * n_cards
    assert tasks.groupby("image_id").ocr_engine.nunique().eq(2).all()  # each card read by both engines
    print(cards.groupby(["lang", "distortion"]).size().unstack())
    print(cards.groupby("distortion").severity.describe().round(2))
    print(f"cards: {len(cards)}; tasks: {len(tasks)} -> {TASKS_A2}")


if __name__ == "__main__":
    main()
