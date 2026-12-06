"""Build the dashboard (PPTX, 16:9) in the layout of the course example, from generated files only.

    python src/build_dashboard.py        # dashboard/Smart_Glasses_Assistant_Dashboard.pptx

Numbers come from the same facts() as the report (src/build_report.py), so the report and the
dashboard cannot disagree. Pictures are the figures the notebook saved to reports/figures/.
"""

from __future__ import annotations

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from build_report import REPO, facts, num, pct, sec
from paths import FIGURES, ROOT

OUT = ROOT / "dashboard" / "Smart_Glasses_Assistant_Dashboard.pptx"
NAVY, NAVY_2, ORANGE = RGBColor(0x14, 0x28, 0x4B), RGBColor(0x1E, 0x3A, 0x66), RGBColor(0xE8, 0xA3, 0x3D)
INK, INK_2, CARD, LINE = RGBColor(0x19, 0x19, 0x19), RGBColor(0x5A, 0x5A, 0x5A), RGBColor(0xF5, 0xF7, 0xFA), RGBColor(0xD9, 0xDE, 0xE6)
WHITE, NOTE = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xFD, 0xF1, 0xDC)
BLUE, GREEN, RED, ORANGE_2 = RGBColor(0x25, 0x7D, 0xE0), RGBColor(0x00, 0x8A, 0x17), RGBColor(0xDC, 0x3C, 0x3D), RGBColor(0xF4, 0x72, 0x30)
FONT = "Arial"
W, H = Inches(13.333), Inches(7.5)
N_SLIDES = 9
FOOTER = "ANL6301  ·  Макпыр Маруа, IT2-2306  ·  1 строка = 1 запрос  ·  4 блока, 06.12.2026  ·  числа из notebooks/final_project.ipynb"


# ------------------------------------------------------------------ drawing helpers
def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    if radius is not None:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line; s.line.width = Pt(0.75)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, runs, size=12, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0):
    """runs: a string, or a list of paragraphs; a paragraph is a string or a list of (text, {style}) pieces."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05); tf.margin_top = tf.margin_bottom = Inches(0.02)
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.line_spacing = align, spacing
        pieces = para if isinstance(para, list) else [(para, {})]
        for t, st in pieces:
            r = p.add_run(); r.text = t
            f = r.font; f.name = FONT
            f.size = Pt(st.get("size", size)); f.bold = st.get("bold", bold)
            f.color.rgb = st.get("color", color)
    return tb


def frame(prs, k, title, subtitle):
    """Header bar with title and page number, orange rule, footer bar — the same on every content slide."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    box(s, 0, 0, W, Inches(0.95), NAVY)
    box(s, 0, Inches(0.95), W, Inches(0.06), ORANGE)
    text(s, Inches(0.4), Inches(0.12), Inches(11), Inches(0.5), title, size=24, color=WHITE, bold=True)
    text(s, Inches(0.4), Inches(0.58), Inches(11.5), Inches(0.3), subtitle, size=11, color=ORANGE)
    text(s, Inches(11.9), Inches(0.25), Inches(1.0), Inches(0.4), f"{k} / {N_SLIDES}", size=13, color=WHITE, align=PP_ALIGN.RIGHT)
    box(s, 0, H - Inches(0.35), W, Inches(0.35), NAVY)
    text(s, Inches(0.4), H - Inches(0.32), Inches(12.5), Inches(0.3), FOOTER, size=9, color=WHITE)
    return s


def kpi(s, x, y, w, h, label, value, note, accent=BLUE):
    box(s, x, y, w, h, CARD, LINE, MSO_SHAPE.ROUNDED_RECTANGLE, 0.06)
    box(s, x, y + Inches(0.08), Inches(0.07), h - Inches(0.16), accent)
    text(s, x + Inches(0.2), y + Inches(0.1), w - Inches(0.3), Inches(0.3), label.upper(), size=9, color=INK_2, bold=True)
    text(s, x + Inches(0.2), y + Inches(0.36), w - Inches(0.3), Inches(0.6), value, size=26, color=NAVY, bold=True)
    text(s, x + Inches(0.2), y + h - Inches(0.48), w - Inches(0.3), Inches(0.42), note, size=9, color=INK_2)


def card(s, x, y, w, h, title, body, fill=CARD, size=11):
    box(s, x, y, w, h, fill, LINE, MSO_SHAPE.ROUNDED_RECTANGLE, 0.05)
    paras = [[(title, {"bold": True, "size": size + 1, "color": NAVY})]] + (body if isinstance(body, list) else [body])
    text(s, x + Inches(0.18), y + Inches(0.12), w - Inches(0.36), h - Inches(0.2), paras, size=size, spacing=1.1)


def note(s, x, y, w, h, body, size=11):
    box(s, x, y, w, h, NOTE, ORANGE, MSO_SHAPE.ROUNDED_RECTANGLE, 0.15)
    text(s, x + Inches(0.15), y, w - Inches(0.3), h, body, size=size, anchor=MSO_ANCHOR.MIDDLE)


def picture(s, name, x, y, max_w, max_h):
    """Place a saved figure inside the box, keeping its proportions."""
    path = FIGURES / f"{name}.png"
    iw, ih = Image.open(path).size
    scale = min(max_w / iw, max_h / ih)
    w, h = int(iw * scale), int(ih * scale)
    s.shapes.add_picture(str(path), x + (max_w - w) // 2, y + (max_h - h) // 2, Emu(w), Emu(h))


# ------------------------------------------------------------------ slides
def build():
    F = facts()
    ins, m, df = F["ins"], F["m"], F["df"]
    prs = Presentation(); prs.slide_width, prs.slide_height = W, H

    # 1. title
    s = prs.slides.add_slide(prs.slide_layouts[6])
    box(s, 0, 0, W, H, NAVY); box(s, 0, 0, Inches(0.12), H, ORANGE)
    text(s, Inches(0.7), Inches(0.6), Inches(12), Inches(0.4), "ANL6301  ·  INTRODUCTION TO DATA SCIENCE  ·  ИТОГОВЫЙ ПРОЕКТ", size=12, color=ORANGE, bold=True)
    text(s, Inches(0.7), Inches(1.1), Inches(12), Inches(1.4),
         ["Контекстный ассистент для умных очков:", "скорость и правильность ответа"], size=36, color=WHITE, bold=True)
    text(s, Inches(0.7), Inches(2.7), Inches(11.5), Inches(0.9),
         "Вопрос. От чего зависят скорость и правильность ответа ассистента, помогает ли история диалога на уточняющих "
         "вопросах и можно ли заранее предсказать неверный ответ?", size=15, color=WHITE)
    for i, (lab, val) in enumerate((("СТЕЙКХОЛДЕР", "Команда диплома и научный руководитель: какой OCR и VLM брать, нужен ли контекст"),
                                    ("ЕДИНИЦА НАБЛЮДЕНИЯ", "1 строка = 1 запрос к контуру ASR → OCR → VLM → TTS"),
                                    ("ДАННЫЕ", f"{F['clean_rows']} реальных запросов · 4 блока · COCO, FLEURS, собственные карточки"))):
        x = Inches(0.7 + i * 4.05)
        box(s, x, Inches(3.9), Inches(3.8), Inches(1.5), NAVY_2, None, MSO_SHAPE.ROUNDED_RECTANGLE, 0.08)
        text(s, x + Inches(0.2), Inches(4.0), Inches(3.4), Inches(0.3), lab, size=10, color=ORANGE, bold=True)
        text(s, x + Inches(0.2), Inches(4.35), Inches(3.4), Inches(1.0), val, size=13, color=WHITE)
    text(s, Inches(0.7), Inches(5.75), Inches(12), Inches(0.4),
         "Автор: Макпыр Маруа, IT2-2306  ·  тема из дипломного проекта команды: Макпыр Маруа, Макпыр Алуа, Токтарбай Адилет",
         size=12, color=WHITE)
    text(s, Inches(0.7), Inches(6.2), Inches(12), Inches(0.6),
         "Ограничение: стенд — сервер (MacBook Air M4), а не сами очки; карточки и фото COCO — не поле зрения очков.",
         size=11, color=ORANGE)

    # 2. data quality
    s = frame(prs, 2, "Качество данных", "Что почистили до графиков  ·  сырые файлы не перезаписывали")
    cards = [("попыток в логе", F["raw_rows"], f"{F['raw_cols']} столбцов, JSONL", BLUE),
             ("запросов после очистки", F["clean_rows"], "ключ task_id уникален", GREEN),
             ("повторные попытки", F["raw_rows"] - F["clean_rows"], "пилот + 1 тайм-аут ASR", ORANGE_2),
             ("выбросы IQR", F["n_outliers"], "помечены, не удалены", ORANGE),
             ("холодный старт VLM", F["n_cold"], "флаг is_cold, признак модели", RED)]
    for i, (lab, val, nt, col) in enumerate(cards):
        kpi(s, Inches(0.4 + i * 2.52), Inches(1.25), Inches(2.35), Inches(1.45), lab, f"{val}", nt, col)
    steps = ["1. Имена столбцов → snake_case.", "2. Типы: даты, категории, логические флаги.",
             "3. Дубликаты по task_id: последняя успешная попытка, n_attempts сохранён.",
             "4. Пропуски: «этап не применялся» ≠ «этап упал»; задержку не заполняем.",
             "5. Выбросы задержки: IQR внутри конвейера, флаг latency_outlier.",
             "6. Метки: единый словарь (kk → kz, имена моделей)."]
    card(s, Inches(0.4), Inches(2.95), Inches(7.0), Inches(3.9), "Политика очистки (порядок важен)", steps, size=12)
    card(s, Inches(7.65), Inches(2.95), Inches(5.3), Inches(3.9), "Как читать пропуски",
         ["Пропуск в vlm_ms или ocr_ms почти всегда структурный: в блоке D работает только ASR, в A2 — только OCR.",
          "", f"Доля пустых ячеек: {num(F['miss_raw'], 3)} → {num(F['miss_clean'], 3)} — не из-за заполнения, а из-за новых полных флагов.",
          "", [("Нельзя молча удалять: ", {"bold": True, "color": RED}), ("долгие ответы — реальный опыт пользователя.", {})]], size=12)

    # 3. KPIs
    s = frame(prs, 3, "Ключевые показатели", "Все запросы  ·  задержка в секундах  ·  пороги из спецификации требований")
    nfr01, nfr02 = ins.loc["NFR-01_share_within", "statistic"], ins.loc["NFR-02_share_within", "statistic"]
    row1 = [("медиана VLM", sec(df.vlm_ms.median()), f"3B {sec(F['vlm_med_model']['qwen2.5vl:3b'])} · 7B {sec(F['vlm_med_model']['qwen2.5vl:7b'])}", BLUE),
            ("p90 VLM · NFR-02", sec(ins.loc["NFR-02_p90_vlm_ms", "statistic"]), "порог 5 с — не выполняется", RED),
            ("OCR ≤ 2 с · NFR-01", pct(nfr01), f"нужно ≥ 95% · p95 {sec(ins.loc['NFR-01_p95_ocr_ms', 'statistic'], 2)}", GREEN)]
    row2 = [("ответ ≤ 120 символов · NFR-07", pct(F["nfr07"]), "краткий ответ на дисплей", GREEN),
            ("правильно: чтение текста", pct(F["acc_block"]["A"]), "блок A, CER ≤ 0,10", BLUE),
            ("правильно: вопросы о предметах", pct(F["acc_block"]["B"]), "блок B, судья проверен вручную", ORANGE_2)]
    for r, row in enumerate((row1, row2)):
        for i, (lab, val, nt, col) in enumerate(row):
            kpi(s, Inches(0.4 + i * 4.2), Inches(1.25 + r * 1.65), Inches(4.0), Inches(1.5), lab, val, nt, col)
    card(s, Inches(0.4), Inches(4.65), Inches(8.3), Inches(2.3), "Сравнение OCR-движков (блоки A + A2, средний CER)",
         [f"Tesseract: en {num(F['ocr_cer_eng_lang'].loc['tesseract', 'en'], 3)} · ru {num(F['ocr_cer_eng_lang'].loc['tesseract', 'ru'], 3)} · kz {num(F['ocr_cer_eng_lang'].loc['tesseract', 'kz'], 3)}  ·  медиана {sec(F['ocr_med_engine']['tesseract'], 2)}",
          f"EasyOCR:   en {num(F['ocr_cer_eng_lang'].loc['easyocr', 'en'], 3)} · ru {num(F['ocr_cer_eng_lang'].loc['easyocr', 'ru'], 3)} · kz {num(F['ocr_cer_eng_lang'].loc['easyocr', 'kz'], 3)}  ·  медиана {sec(F['ocr_med_engine']['easyocr'], 2)}",
          "", f"Текст через VLM точнее чистого OCR: правильных {pct(F['acc_network']['online'])} против {pct(F['acc_network']['offline'])}."], size=12)
    note(s, Inches(8.95), Inches(4.65), Inches(4.0), Inches(2.3),
         [[("Вывод: ", {"bold": True}), ("узкое место — VLM, а не OCR. Даже модель 3B не укладывается в 5 с на этом стенде.", {})]], size=13)

    # 4. EDA: speed
    s = frame(prs, 4, "Разведка · скорость", "Каждый график — тезис  ·  matplotlib для диагностики")
    picture(s, "01_ecdf_latency_nfr", Inches(0.3), Inches(1.15), Inches(6.5), Inches(3.4))
    picture(s, "06_line_vlm_over_time", Inches(6.85), Inches(1.15), Inches(6.2), Inches(3.4))
    note(s, Inches(0.4), Inches(4.75), Inches(6.2), Inches(0.9),
         f"Почти весь OCR левее порога 2 с, VLM целиком правее 5 с. Ступенька OCR — два движка.", size=12)
    note(s, Inches(6.85), Inches(4.75), Inches(6.1), Inches(0.9),
         f"Сессия 1 медленнее: медиана {sec(F['s1_med'])} против {sec(F['rest_med'])}. Учитываем сессию в модели.", size=12)
    text(s, Inches(0.4), Inches(5.85), Inches(12.5), Inches(1.1),
         [f"Длина ответа почти не влияет на время (ρ Спирмена = {num(F['rho_len'])}): время уходит на картинку и промпт, а не на слова.",
          f"Холодный старт: медиана {sec(F['cold_med'])} против {sec(F['warm_med'])} у модели в памяти."], size=12, color=INK_2)

    # 5. EDA: quality
    s = frame(prs, 5, "Разведка · качество", "seaborn для сравнения групп и интервалов")
    picture(s, "08_line_a2_dose_response", Inches(0.3), Inches(1.15), Inches(7.4), Inches(2.6))
    picture(s, "02_box_ocr_cer_lang_distortion", Inches(7.8), Inches(1.15), Inches(5.3), Inches(2.6))
    picture(s, "09_point_asr_wer_snr", Inches(0.3), Inches(3.9), Inches(7.4), Inches(2.6))
    dw, hal = F["d_wer"], F["d_halluc"]
    card(s, Inches(7.9), Inches(3.9), Inches(5.05), Inches(3.05), "Тезисы",
         [f"• Доза → эффект: CER OCR {num(F['a2_lo'], 2)} при слабом и {num(F['a2_hi'], 2)} при сильном искажении; наклон вреднее темноты.",
          f"• Русский OCR не хуже английского, казахский хуже: CER {num(F['ocr_cer_lang']['kz'], 3)} против {num(F['ocr_cer_lang']['en'], 3)}.",
          f"• Живая речь: медиана WER en {num(F['d_wer_med']['en'], 2)}, ru {num(F['d_wer_med']['ru'], 2)}, kz {num(F['d_wer_med']['kz'], 2)}.",
          f"• Если задать язык казахскому, Whisper чаще «галлюцинирует» на шуме: {int(hal.loc['kz', 'given'])} случаев против {int(hal.loc['kz', 'auto'])}."], size=11)

    # 6. hypotheses
    s = frame(prs, 6, "Гипотезы и неопределённость", f"α = 0,05  ·  поправка Бонферрони на {F['n_tests']} проверок  ·  p — не вероятность, что H0 верна")
    mc, wl, kw, chi, kz = (ins.loc[k] for k in ("context_mcnemar", "context_latency_wilcoxon", "cyrillic_kruskal", "correct_by_query_chi2", "hint_wilcoxon_kz"))
    def pfmt(p):
        return f"p = {p:.1e}".replace(".", ",") if p < 0.001 else f"p = {num(p, 3)}"
    hyps = [("A. История диалога", "H0: доля правильных уточнений одинакова", "McNemar exact (пары)", pfmt(mc.p_value), False,
             f"{pct(mc.model_metric)} против {pct(mc.baseline_metric)}; несогласных пар {F['better_hist'] + F['better_none']} из {F['n_pairs']}. Мало данных, эффект не доказан.", ORANGE),
            ("B. Кириллица и OCR", "H0: CER одинаков для en, ru, kz", "Kruskal–Wallis + Mann–Whitney", pfmt(kw.p_value), True,
             f"kz хуже en (r = {num(ins.loc['cyrillic_mw_kz_vs_en', 'effect'])}); ru ≈ en (r = {num(ins.loc['cyrillic_mw_ru_vs_en', 'effect'])}).", GREEN),
            ("C. Тип вопроса", "H0: правильность не зависит от типа", "χ² независимости", pfmt(chi.p_value), True,
             f"V Крамера {num(chi.effect, 2)}: «что это» {pct(F['acc_query']['what_is'], 0)}, «сколько» {pct(F['acc_query']['count'], 0)}, «для чего» {pct(F['acc_query']['purpose'], 0)}.", BLUE),
            ("D. Подсказка языка", "H0: WER с подсказкой и без одинаков", "Wilcoxon (пары), kz", pfmt(kz.p_value), True,
             f"Эффект обратный: WER {num(kz.baseline_metric, 3)} → {num(kz.model_metric, 3)}. Не задавать язык жёстко.", RED)]
    for i, (title, h0, test, p, sig, concl, col) in enumerate(hyps):
        x = Inches(0.4 + i * 3.17)
        box(s, x, Inches(1.25), Inches(3.0), Inches(0.12), col)
        box(s, x, Inches(1.37), Inches(3.0), Inches(3.55), CARD, LINE, MSO_SHAPE.RECTANGLE)
        text(s, x + Inches(0.15), Inches(1.5), Inches(2.7), Inches(3.35),
             [[(title, {"bold": True, "size": 14, "color": NAVY})], [(h0, {"size": 10, "color": INK_2})], "",
              [(test, {"bold": True, "size": 11})], [(p, {"bold": True, "size": 22, "color": GREEN if sig else ORANGE_2})],
              [("Отвергаем H0" if sig else "Не отвергаем H0", {"bold": True, "size": 12})], "", [(concl, {"size": 11})]], spacing=1.05)
    note(s, Inches(0.4), Inches(5.15), Inches(12.55), Inches(0.95),
         f"Значимо, но практически мало: история удлиняет ответ VLM на {wl.model_metric:.0f} мс по медиане (Wilcoxon, {pfmt(wl.p_value)}) — "
         f"около {pct(wl.model_metric / df.vlm_ms.median())} от времени ответа. По времени контекст почти бесплатен.", size=12)

    # 7. models
    s = frame(prs, 7, "Модели", "Только признаки, известные до запроса  ·  baseline обязателен  ·  без утечки")
    picture(s, "12_classification_cm_roc_pr", Inches(0.3), Inches(1.15), Inches(12.7), Inches(3.3))
    mk = [("OLS R² · log(vlm_ms)", num(F["ols_r2"], 3), f"n = {F['vlm_n']}; 7B +{num(F['coefs'].loc['C(model_vlm)[T.qwen2.5vl:7b]', 'pct_effect'], 0)}%", BLUE),
          ("MAE задержки", sec(m("regression_log_vlm_ms", "linear_regression", "test", "MAE_ms"), 2),
           f"baseline {sec(m('regression_log_vlm_ms', 'baseline_mean', 'test', 'MAE_ms'), 2)}", GREEN),
          ("ROC-AUC: неверный ответ", num(m("classification_is_wrong", "logistic_regression", "test", "roc_auc"), 2), "baseline 0,50 · лог. регрессия", GREEN),
          (f"recall при пороге {num(F['thr'], 2)}", num(m("classification_is_wrong", F["thr_model"], "test", "recall"), 2),
           f"поймано {F['tp']} из {F['tp'] + F['fn']} ошибок", ORANGE_2)]
    for i, (lab, val, nt, col) in enumerate(mk):
        kpi(s, Inches(0.4 + i * 3.17), Inches(4.6), Inches(3.0), Inches(1.4), lab, val, nt, col)
    note(s, Inches(0.4), Inches(6.15), Inches(12.55), Inches(0.85),
         f"Порог по цене ошибки: пропуск неверного ответа в 3 раза дороже ложной тревоги. Time split (сессии 1–3 → 4): ROC-AUC "
         f"{num(m('classification_is_wrong', 'logistic_regression', 'time_s4', 'roc_auc'), 2)} — модель не держится за одну сессию.", size=12)

    # 8. decisions
    s = frame(prs, 8, "Решения для команды диплома", "Три–пять глаголов, а не «в ходе анализа было выявлено»")
    recs = [("Перенести VLM", "на сервер с GPU или взять модель меньше и перемерить: NFR-02 на этом стенде недостижим даже для 3B."),
            ("Читать текст через VLM", f"а OCR оставить для офлайна: правильных {pct(F['acc_network']['online'])} против {pct(F['acc_network']['offline'])}; в офлайне — Tesseract."),
            ("Не задавать язык жёстко", "для казахского: подсказка языка повышает WER на шуме; качество OCR для kz проверять отдельно."),
            ("Просить выровнять кадр", "наклон — самое вредное искажение; модель риска подскажет, когда переснять."),
            ("Оставить контекст", f"он почти бесплатен по времени (+{wl.model_metric:.0f} мс), но пользу проверить на большем числе пар.")]
    for i, (verb, body) in enumerate(recs):
        y = Inches(1.25 + i * 1.12)
        box(s, Inches(0.4), y, Inches(12.55), Inches(1.0), CARD, LINE, MSO_SHAPE.ROUNDED_RECTANGLE, 0.08)
        box(s, Inches(0.55), y + Inches(0.15), Inches(0.7), Inches(0.7), NAVY, None, MSO_SHAPE.ROUNDED_RECTANGLE, 0.15)
        text(s, Inches(0.55), y + Inches(0.15), Inches(0.7), Inches(0.7), f"0{i + 1}", size=16, color=WHITE, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        text(s, Inches(1.45), y + Inches(0.1), Inches(11.3), Inches(0.85),
             [[(verb, {"bold": True, "size": 15, "color": NAVY})], body], size=12)

    # 9. limitations
    s = frame(prs, 9, "Ограничения и «чему не верить»", "Что эти числа говорят и чего не говорят")
    lims = [("Сервер ≠ очки", "Замеры на MacBook Air M4; ML Kit на устройстве не измерялся. Задержки на сервере с GPU будут другими."),
            ("Синтетика ≠ поле зрения", "Карточки сгенерированы кодом, фото COCO — не кадры с очков. Качество перепроверить на снимках Rokid."),
            ("Судья по ключевым словам", f"Ручная проверка {F['judge_n']} ответов: согласие {F['judge_agree']} из {F['judge_n']}, ошибки в обе стороны."),
            ("Малый N", f"{F['n_pairs']} пар для контекста — мощности мало, «не значимо» ≠ «бесполезно»."),
            ("Нестационарность", "Первая сессия медленнее, нагрев меняется; новая версия Ollama или модели сдвинет задержки.")]
    for i, (t, b) in enumerate(lims):
        col, row = i % 2, i // 2
        card(s, Inches(0.4 + col * 6.35), Inches(1.25 + row * 1.6), Inches(6.2), Inches(1.45), t, [b], size=12)
    card(s, Inches(6.75), Inches(4.45), Inches(6.2), Inches(1.45), "Как воспроизвести",
         [f"{REPO}", "python src/run_notebooks.py → python src/build_report.py → python src/build_dashboard.py"], size=11)
    prs.save(OUT)
    print(f"saved {OUT.relative_to(ROOT)}: {len(prs.slides)} slides")


if __name__ == "__main__":
    build()
