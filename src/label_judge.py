"""Manual check of the keyword judge: the author labels 30 model answers by hand.

    python src/label_judge.py

Shows one answer at a time (WITHOUT the judge's verdict, so it cannot bias the author) and
records the author's own key press: 1 = correct, 0 = wrong (digits work on any keyboard
layout). Each answer is saved at once to data/raw/judge_manual_labels.csv, so the script can be closed and restarted: it continues
where it stopped. Part 3 of notebooks/final_project.ipynb compares these labels with the automatic judge.
"""

from __future__ import annotations

import pandas as pd

from paths import JUDGE_LABELS, JUDGE_SAMPLE

QUESTION = {"count": "Сколько их?", "purpose": "Для чего это?", "what_is": "Что это?"}
RULE = {"count": "верно, если названо правильное число",
        "purpose": "верно, если сказано, для чего нужен этот объект",
        "what_is": "верно, если назван этот объект (синонимы можно)"}


def main():
    sample = pd.read_csv(JUDGE_SAMPLE)
    done = pd.read_csv(JUDGE_LABELS) if JUDGE_LABELS.exists() else pd.DataFrame(columns=["task_id", "manual_is_correct"])
    labels = dict(zip(done.task_id, done.manual_is_correct))
    print("Разметка ответов модели. Отвечай: 1 — верно, 0 — неверно, q — выйти (прогресс сохраняется).\n")
    for i, r in enumerate(sample.itertuples(), start=1):
        if r.task_id in labels:
            continue
        print(f"[{i}/{len(sample)}]  вопрос: {QUESTION[r.query_type]}   ({RULE[r.query_type]})")
        print(f"        правда: {r.reference}")
        print(f"        ответ модели: {r.answer_text}")
        while True:
            key = input("        верно? 1 = да, 0 = нет: ").strip().lower()
            if key == "q":
                print("Остановлено. Запусти снова — продолжится с этого места.")
                return
            if key in ("1", "0"):
                break
            print("        введи 1 или 0")
        labels[r.task_id] = key == "1"
        # save after every answer: nothing is lost if the window is closed
        pd.DataFrame({"task_id": list(labels), "manual_is_correct": list(labels.values())}).to_csv(JUDGE_LABELS, index=False)
        print()
    print(f"Готово: размечено {len(labels)} ответов -> {JUDGE_LABELS}. Окно можно закрыть.")


if __name__ == "__main__":
    main()
