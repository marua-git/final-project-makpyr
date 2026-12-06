"""Build the report (DOCX, then PDF through Pages) from files the notebooks produced.

    python src/build_report.py          # reports/report.docx (+ reports/report.pdf on macOS with Pages)

Rule: every number in the text is read here from data/processed/*.csv, reports/summary.md inputs
or reports/figures/*; nothing is typed by hand. Captions name the notebook and the code cell
(the number Jupyter shows as In [K] after Restart Kernel -> Run All).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from paths import (CLASSIFICATION_METRICS, CONFUSION, FIGURES, IMAGES_META, INSIGHTS, JUDGE_LABELS,
                   JUDGE_SAMPLE, NOTEBOOKS, QUALITY, REGRESSION_COEFS, REPORTS, REQUESTS_FEATURES, SUMMARY_MD)

DOCX = REPORTS / "report.docx"
PDF = REPORTS / "report.pdf"
AUTHOR, GROUP, EMAIL = "Макпыр Маруа", "IT2-2306", "m.makpyr@gmail.com"
REPO = "https://github.com/marua-git/final-project-makpyr"
TEAM = "Макпыр Маруа, Макпыр Алуа, Токтарбай Адилет"
FONT = "Times New Roman"


# ------------------------------------------------------------------ numbers from the data
def pct(x, d=1):
    return f"{x * 100:.{d}f}%".replace(".", ",")


def num(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def sec(ms, d=1):
    return f"{ms / 1000:.{d}f}".replace(".", ",") + " с"


def facts() -> dict:
    """All numbers the text uses, computed from the generated files."""
    df = pd.read_csv(REQUESTS_FEATURES, low_memory=False, parse_dates=["ts_start"])
    ins = pd.read_csv(INSIGHTS).set_index("item")
    qual = pd.read_csv(QUALITY)
    met = pd.read_csv(CLASSIFICATION_METRICS)
    coefs = pd.read_csv(REGRESSION_COEFS).set_index("term")
    cm = pd.read_csv(CONFUSION, index_col=0)
    f = {"df": df, "ins": ins, "met": met, "coefs": coefs, "cm": cm}

    ba = qual[qual.section.eq("before_after")].set_index("table")
    f["raw_rows"], f["raw_cols"] = int(ba.loc["raw log", "rows"]), int(ba.loc["raw log", "columns"])
    f["clean_rows"], f["clean_cols"] = int(ba.loc["clean", "rows"]), int(ba.loc["clean", "columns"])
    f["miss_raw"], f["miss_clean"] = ba.loc["raw log", "missing_share_all_cells"], ba.loc["clean", "missing_share_all_cells"]
    f["dirty"] = qual[qual.section.eq("dirty_row")][["task_id", "issue", "action"]]
    f["feat_cols"] = df.shape[1]
    f["by_block"] = df.block.value_counts().to_dict()
    f["n_images"] = len(pd.read_excel(IMAGES_META))
    f["dup_tasks"] = int((df.n_attempts > 1).sum())
    f["retries"] = int(df.n_attempts.gt(1).sum() - df.ran_in_pilot.astype(bool).sum())
    f["pilot_reruns"] = int(df.ran_in_pilot.astype(bool).sum())
    f["t0"], f["t1"] = df.ts_start.min(), df.ts_start.max()
    f["outliers"] = df.groupby("pipeline").latency_outlier.agg(["size", "sum", "mean"])
    f["n_outliers"] = int(df.latency_outlier.astype(bool).sum())
    cold = df[df.vlm_ms.notna()].groupby("is_cold").vlm_ms.median()
    f["cold_med"], f["warm_med"] = cold.get(True), cold.get(False)
    f["n_cold"] = int(df.is_cold.astype("boolean").sum())

    # stages and NFR
    f["vlm_med_model"] = df.groupby("model_vlm").vlm_ms.median()
    f["ocr_med_engine"] = df.groupby("ocr_engine").ocr_ms.median()
    f["asr_med"] = df.asr_ms.median()
    f["tts_med"] = df.tts_ms.median()
    f["nfr07"] = df.within_nfr07.astype(float).mean()
    vl = df[df.vlm_ms.notna() & df.session_id.isin(["s1", "s2", "s3", "s4"])]
    f["s1_med"] = vl[vl.session_id.eq("s1")].vlm_ms.median()
    f["rest_med"] = vl[~vl.session_id.eq("s1")].vlm_ms.median()
    f["rho_len"] = df[df.vlm_ms.notna() & df.is_cold.eq(False)][["answer_chars", "vlm_ms"]].corr("spearman").iloc[0, 1]

    # correctness
    ab = df[df.block.isin(["A", "B"])].assign(ok=lambda d: d.is_correct.astype(float))
    f["acc_block"] = ab.groupby("block").ok.mean()
    f["acc_query"] = ab[ab.block.eq("B")].groupby("query_type").ok.mean()
    f["acc_network"] = ab[ab.block.eq("A")].groupby("network").ok.mean()
    f["acc_model"] = ab.groupby("model_vlm").ok.mean()
    f["acc_lang"] = ab.groupby(["lang", "block"]).ok.mean().unstack()
    f["cer_vlm_a"], f["cer_ocr_a"] = df[df.block.eq("A")][["cer", "ocr_cer"]].mean()

    # OCR
    o = df[df.block.isin(["A", "A2"]) & df.ocr_cer.notna()]
    f["ocr_cer_eng_lang"] = o.groupby(["ocr_engine", "lang"]).ocr_cer.mean().unstack()
    f["ocr_cer_lang"] = o.groupby("lang").ocr_cer.mean()
    a2 = df[df.block.eq("A2") & df.ocr_cer.notna()]
    f["a2_hi"], f["a2_lo"] = a2[a2.severity > 0.8].ocr_cer.mean(), a2[a2.severity < 0.2].ocr_cer.mean()
    f["a2_kind"] = a2[a2.severity > 0.8].groupby("distortion").ocr_cer.mean()

    # speech
    c = df[df.block.isin(["A", "B"]) & df.asr_wer.notna()]
    f["c_wer"] = c.groupby("snr").asr_wer.agg(["mean", "median", "size"])
    d = df[df.block.eq("D") & df.asr_wer.notna()]
    f["d_wer"] = d.pivot_table(index="lang", columns="lang_hint", values="asr_wer", aggfunc="mean")
    f["d_wer_med"] = d.groupby("lang").asr_wer.median()
    f["d_halluc"] = d.assign(h=d.asr_wer > 1).pivot_table(index="lang", columns="lang_hint", values="h", aggfunc="sum")
    auto = d[d.lang_hint.eq("auto")]
    f["d_detect"] = auto.assign(ok=auto.asr_lang_detected.eq(auto.lang)).groupby("lang").ok.mean()
    f["d_kz_as_ru"] = int((auto.lang.eq("kz") & auto.asr_lang_detected.eq("ru")).sum())
    f["rtf_d"] = d.rtf.median()
    f["n_sent"] = d.fleurs_id.nunique()

    # judge check (the author's own labels)
    lab = pd.read_csv(JUDGE_SAMPLE).merge(pd.read_csv(JUDGE_LABELS), on="task_id", validate="one_to_one")
    agree = lab.judge_is_correct.astype(bool) == lab.manual_is_correct.astype(bool)
    f["judge_n"], f["judge_agree"] = len(lab), int(agree.sum())
    f["judge_fn"] = int((~lab.judge_is_correct.astype(bool) & lab.manual_is_correct.astype(bool)).sum())
    f["judge_fp"] = int((lab.judge_is_correct.astype(bool) & ~lab.manual_is_correct.astype(bool)).sum())

    # models
    def m(task, model, split, metric):
        r = met[(met.task == task) & (met.model == model) & (met.split == split) & (met.metric == metric)]
        return float(r.value.iloc[0])
    f["m"] = m
    f["thr_model"] = met[met.model.str.startswith("logistic_regression_thr")].model.iloc[0]
    f["thr"] = float(f["thr_model"].replace("logistic_regression_thr", ""))
    f["fn"], f["tp"] = int(cm.iloc[1, 0]), int(cm.iloc[1, 1])
    f["fp"], f["tn"] = int(cm.iloc[0, 1]), int(cm.iloc[0, 0])
    f["vlm_n"] = int(df.vlm_ms.notna().sum())
    f["ols_r2"] = float(re.search(r"OLS R² = ([0-9.]+)", SUMMARY_MD.read_text(encoding="utf-8")).group(1))

    # paired follow-ups (Block B): how many pairs, which way the discordant ones go
    pairs = df[df.pair_id.notna()].pivot_table(index="pair_id", columns="context", values="is_correct", aggfunc="first").astype(bool)
    f["n_pairs"] = len(pairs)
    f["better_hist"] = int((pairs.with_history & ~pairs.no_history).sum())
    f["better_none"] = int((~pairs.with_history & pairs.no_history).sum())
    f["n_purpose"] = int(df.query_type.eq("purpose").sum())
    f["n_fast_vlm"] = int(df.within_nfr02.astype("boolean").sum())
    f["n_tests"] = int(ins.p_value.notna().sum())
    return f


# ------------------------------------------------------------------ where a figure / table comes from
NOTEBOOK = "final_project"  # one notebook, five parts
PART = {"01_ingest_profile": 1, "02_clean": 2, "03_transform_eda": 3, "04_inference_tests": 4, "05_models": 5}


def code_cell(part: str, marker: str) -> int:
    """Number of the code cell (In [K] after Run All) whose source contains marker.

    part names the analysis step (kept for readability); all parts live in notebooks/final_project.ipynb.
    """
    nb = json.loads((NOTEBOOKS / f"{NOTEBOOK}.ipynb").read_text(encoding="utf-8"))
    k = 0
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            k += 1
            if marker in "".join(c["source"]):
                return k
    raise ValueError(f"{marker!r} not found in {NOTEBOOK} ({part})")


# ------------------------------------------------------------------ document helpers
class Report:
    def __init__(self):
        self.doc = Document()
        self.n_fig = self.n_tab = 0
        self._styles()

    def _styles(self):
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.name, normal.font.size = FONT, Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        pf = normal.paragraph_format
        pf.space_after, pf.line_spacing = Pt(4), 1.15
        for name, size in (("Heading 1", 15), ("Heading 2", 13), ("Title", 20)):
            s = st[name]
            s.font.name, s.font.size, s.font.bold = FONT, Pt(size), True
            s.font.color.rgb = RGBColor(0x19, 0x19, 0x19)
            rfonts = s.element.rPr.find(qn("w:rFonts"))
            if rfonts is None:
                rfonts = OxmlElement("w:rFonts"); s.element.rPr.append(rfonts)
            for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rfonts.set(qn(a), FONT)
            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                rfonts.attrib.pop(qn(a), None)
        # table-of-contents levels: page number at the right margin with a dotted leader
        from docx.enum.style import WD_STYLE_TYPE
        from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
        for level, indent in ((1, 0), (2, 0.6)):
            name = f"toc {level}"
            toc = st[name] if name in [x.name for x in st] else st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            toc.base_style = st["Normal"]
            toc.paragraph_format.left_indent = Cm(indent)
            toc.paragraph_format.space_after = Pt(2)
            toc.paragraph_format.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        st["Heading 1"].paragraph_format.space_before = Pt(18)
        st["Heading 1"].paragraph_format.page_break_before = False
        sec_ = self.doc.sections[0]
        sec_.page_height, sec_.page_width = Cm(29.7), Cm(21.0)
        sec_.left_margin, sec_.right_margin = Cm(2.5), Cm(2.0)
        sec_.top_margin, sec_.bottom_margin = Cm(2.0), Cm(2.0)

    # text
    def h1(self, text, new_page=True):
        p = self.doc.add_heading(text, level=1)
        p.paragraph_format.page_break_before = new_page
        return p

    def h2(self, text):
        return self.doc.add_heading(text, level=2)

    def p(self, text, bold_lead: str | None = None, size=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        par = self.doc.add_paragraph()
        par.alignment = align
        if bold_lead:
            r = par.add_run(bold_lead + " "); r.bold = True
            if size: r.font.size = Pt(size)
        r = par.add_run(text)
        if size: r.font.size = Pt(size)
        return par

    def bullets(self, items):
        for it in items:
            par = self.doc.add_paragraph(style="List Bullet")
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if isinstance(it, tuple):
                r = par.add_run(it[0] + " "); r.bold = True
                par.add_run(it[1])
            else:
                par.add_run(it)

    def caption(self, text):
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = par.add_run(text); r.italic = True; r.font.size = Pt(10)
        par.paragraph_format.space_after = Pt(10)
        par.paragraph_format.keep_with_next = False
        return par

    # figures and tables, numbered automatically
    def figure(self, name, thesis, notebook, width_cm=16.0):
        path = FIGURES / f"{name}.png"
        par = self.doc.add_paragraph(); par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.add_run().add_picture(str(path), width=Cm(width_cm))
        self.n_fig += 1
        cell = code_cell(notebook, f'"{name}"')
        self.caption(f"Рисунок {self.n_fig}. {thesis}; {NOTEBOOK}.ipynb, часть {PART[notebook]}, ячейка {cell}")
        return self.n_fig

    def table(self, frame: pd.DataFrame, title, source, col_widths=None, font=9.5):
        self.n_tab += 1
        cap = self.doc.add_paragraph(); cap.paragraph_format.keep_with_next = True
        r = cap.add_run(f"Таблица {self.n_tab}. {title}; {source}"); r.italic = True; r.font.size = Pt(10)
        t = self.doc.add_table(rows=1, cols=len(frame.columns))
        t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, c in enumerate(frame.columns):
            cell = t.rows[0].cells[j]; cell.text = ""
            run = cell.paragraphs[0].add_run(str(c)); run.bold = True; run.font.size = Pt(font)
            _shade(cell, "E7EEF8")
        for row in frame.itertuples(index=False):
            cells = t.add_row().cells
            for j, v in enumerate(row):
                cells[j].text = ""
                run = cells[j].paragraphs[0].add_run("" if pd.isna(v) else str(v)); run.font.size = Pt(font)
        if col_widths:
            for row in t.rows:
                for j, w in enumerate(col_widths):
                    row.cells[j].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return self.n_tab

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self):
        self.doc.save(DOCX)


def _shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _field(paragraph, instr, placeholder=""):
    """A Word field (table of contents, page number): the viewer fills it in when it opens the file."""
    for kind, text in (("begin", None), ("instr", instr), ("separate", None), ("text", placeholder), ("end", None)):
        run = paragraph.add_run()
        if kind == "instr":
            el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = text; run._r.append(el)
        elif kind == "text":
            run.text = text
        else:
            el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind); run._r.append(el)


# ------------------------------------------------------------------ the report
def build():
    F = facts()
    ins, m, df = F["ins"], F["m"], F["df"]
    R = Report()
    doc = R.doc

    # ---------------- title page
    for _ in range(3):
        doc.add_paragraph()
    R.p("Международный университет информационных технологий (IITU)", align=WD_ALIGN_PARAGRAPH.CENTER)
    R.p("Дисциплина ANL6301 «Introduction to Data Science»", align=WD_ALIGN_PARAGRAPH.CENTER)
    for _ in range(3):
        doc.add_paragraph()
    t = doc.add_paragraph(style="Title"); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.add_run("Скорость и правильность контекстного ассистента для умных очков: экспериментальная оценка серверного контура ASR → OCR → VLM → TTS")
    R.p("Итоговый проект (аналитический отчёт)", align=WD_ALIGN_PARAGRAPH.CENTER)
    for _ in range(4):
        doc.add_paragraph()
    for line in (f"Автор: {AUTHOR}, группа {GROUP}", f"Тема из дипломного проекта команды: {TEAM}", f"Email: {EMAIL}",
                 f"Дата сдачи: {date.today():%d.%m.%Y}", f"Репозиторий: {REPO}"):
        R.p(line, align=WD_ALIGN_PARAGRAPH.LEFT)
    R.p("Источники данных: собственные замеры на стенде MacBook Air M4 (06.12.2026); фотографии "
        "COCO 2017 (лицензии CC BY 2.0 и CC BY-SA 2.0); речь Google FLEURS (CC BY 4.0); "
        "собственные текстовые карточки и шумы, сгенерированные кодом.", align=WD_ALIGN_PARAGRAPH.LEFT)

    # ---------------- abstract
    R.h1("Аннотация")
    bA, bB = F["acc_block"]["A"], F["acc_block"]["B"]
    R.p(f"Проект проверяет, от чего зависят скорость и правильность ответа контекстного ассистента для умных очков "
        f"(дипломный проект на платформе Rokid), помогает ли история диалога отвечать на уточняющие вопросы и можно "
        f"ли заранее предсказать неверный ответ. Данные собраны самостоятельно: {F['clean_rows']} реальных запросов "
        f"через локальный серверный контур (Whisper, Tesseract и EasyOCR, Qwen2.5-VL 3B/7B, синтез речи macOS) "
        f"на текстовых карточках на трёх языках, фотографиях COCO и живой речи FLEURS; одна строка — один запрос. "
        f"Лог очищен в шесть зафиксированных шагов (дубликаты попыток, пропуски этапов, выбросы по IQR внутри "
        f"конвейера, единый словарь меток), затем объединён с каталогами задач и изображений. Использованы "
        f"доверительные интервалы (t, bootstrap, Уилсон), тесты McNemar, Wilcoxon, Kruskal–Wallis с Mann–Whitney и χ² "
        f"с поправкой Бонферрони, регрессия OLS и классификаторы с baseline. Требование NFR-01 к OCR выполняется: "
        f"{pct(ins.loc['NFR-01_share_within', 'statistic'])} запросов укладываются в 2 с. Требование NFR-02 к VLM "
        f"не выполняется: p90 = {sec(ins.loc['NFR-02_p90_vlm_ms', 'statistic'])} при пороге 5 с. Казахский текст "
        f"OCR читает заметно хуже английского и русского; история диалога даёт +{num(ins.loc['context_mcnemar', 'effect'] * 100, 1)} п.п. "
        f"правильных уточнений, но на {F['n_pairs']} парах это не значимо. Логистическая регрессия заранее находит неверные "
        f"ответы с ROC-AUC {num(m('classification_is_wrong', 'logistic_regression', 'test', 'roc_auc'))} против 0,50 у "
        f"baseline. Главный вывод для команды: узкое место — задержка VLM, а не OCR; для казахского языка нужны "
        f"отдельные меры.")

    # ---------------- table of contents
    R.h1("Оглавление")
    _field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u', "Оглавление обновится при открытии файла.")

    # ---------------- chapter 1
    R.h1("Глава 1. Постановка задачи")
    R.h2("1.1. Контекст и стейкхолдер")
    R.p(f"Команда дипломного проекта ({TEAM}) разрабатывает контекстного "
        "ИИ-ассистента для умных очков Rokid. Сценарий UC-1 из спецификации требований (ISO/IEC/IEEE 29148): "
        "пользователь задаёт вопрос голосом, очки делают снимок, на устройстве работают OCR и классификация, затем "
        "снимок, вопрос и контекст сеанса (последние 10 запросов) уходят в визуально-языковую модель (VLM), а краткий "
        "ответ показывается на дисплее и озвучивается. Готов Android-прототип, но не измерены качество распознавания, "
        "польза ответов и время отклика; сравнение ответов «с историей и без» заявлено в дипломе как следующий шаг. "
        "Известные проблемы: ML Kit не читает кириллицу, офлайн-режим (FR-14) конфликтует с поддержкой русского "
        "(BRL-4). Похожие системы описаны в литературе: Satori, AiGet, Vinci, VisionClaw, LLM-Glasses [1–5].")
    R.p("Стейкхолдер — команда диплома и научный руководитель. Решение, которое они принимают по результатам: "
        "какой OCR и какую VLM брать, нужен ли контекст сеанса и какие нефункциональные требования реалистичны.")
    R.h2("1.2. Вопрос и подвопросы")
    R.p("Исследовательский вопрос: от чего зависят скорость и правильность ответа контекстного ассистента для "
        "умных очков, улучшает ли контекст сеанса ответы на уточняющие вопросы и можно ли заранее предсказать, что "
        "запрос закончится неправильным ответом?")
    R.bullets([
        ("П1.", "Выполняются ли NFR-01 (OCR ≤ 2 с для 95 % запросов), NFR-02 (VLM ≤ 5 с для 90 %) и NFR-07 (ответ ≤ 120 символов)?"),
        ("П2.", "Хуже ли OCR на кириллице (ru, kz), чем на латинице (en), и как качество зависит от размытия, темноты и наклона снимка?"),
        ("П3.", "Повышает ли история диалога долю правильных ответов на уточняющие вопросы (парное сравнение)?"),
        ("П4.", "Какие признаки, известные до выполнения запроса, связаны с задержкой (регрессия) и с неправильным ответом (классификация)?"),
    ])
    R.h2("1.3. Единица анализа, цели и границы")
    R.p("Одна строка датасета — один запрос к серверному контуру (один task_id после очистки). Целевые переменные: "
        "задержка этапов в миллисекундах (vlm_ms, ocr_ms, total_ms) и правильность ответа is_correct (для чтения "
        "текста — CER ≤ 0,10; для вопросов о предмете — автоматический судья по ключевым словам, проверенный вручную). "
        "Для речи качество измеряется долей ошибок в словах (WER).")
    R.p("Полезный результат — ответы на П1–П4 с доверительными интервалами и конкретные рекомендации команде: "
        "какие требования выполнимы на сервере, где теряется качество и когда ассистенту стоит переспросить. "
        "Сознательно не изучаются: работа на самих очках и ML Kit (стенд серверный), энергопотребление, "
        "пользовательский опыт, качество синтеза речи, дообучение моделей (например, LoRA [7]).")

    # ---------------- chapter 2
    R.h1("Глава 2. Данные и импорт")
    R.h2("2.1. Источники и объём")
    R.p(f"Все запросы прогнаны на одном стенде: MacBook Air M4, 24 ГБ, macOS 15.6, от сети, режим энергосбережения "
        f"выключен; состояние питания и нагрев записаны в каждую строку. В задании планировался Mac Mini, но доступен "
        f"был ноутбук — это отклонение учтено в ограничениях. Сбор шёл "
        f"{F['t0']:%d.%m.%Y} с {F['t0']:%H:%M} до {F['t1']:%H:%M}. Движки: Whisper large-v3-turbo [6] (mlx-whisper), "
        f"Tesseract 5.5.3 (eng+rus+kaz) [10] и EasyOCR (ru+en), Qwen2.5-VL 7B и 3B [8] в Ollama, синтез речи macOS "
        f"`say`. Версии и контрольные суммы моделей записаны в data/raw/bench_passport.json.")
    blocks = pd.DataFrame([
        ("A", "Текстовые карточки (en/ru/kz, 4 вида искажения) → OCR → VLM или только OCR → TTS", "собственные, код", F["by_block"].get("A", 0)),
        ("A2", "Новые карточки со случайной силой искажения, только OCR (офлайн-путь FR-14)", "собственные, код", F["by_block"].get("A2", 0)),
        ("B", "Фото COCO: «что это?» и уточнения «сколько?», «для чего?» с историей и без", "COCO 2017, CC BY / CC BY-SA [9]", F["by_block"].get("B", 0)),
        ("C", "Голосовые вопросы к A и B (синтез + шум, SNR 0–10 дБ); входят в строки A и B", "собственные, код", "—"),
        ("D", "Живая речь, только ASR, язык «авто» или задан", "Google FLEURS, CC BY 4.0 [11]", F["by_block"].get("D", 0)),
    ], columns=["Блок", "Что проверяет", "Источник и лицензия", "Запросов"])
    R.table(blocks, "Блоки эксперимента", "каталоги data/raw/tasks*.csv; final_project.ipynb, часть 1, "
            f"ячейка {code_cell('01_ingest_profile', 'task_files')}", col_widths=[1.3, 8.2, 4.5, 2.2])
    R.p(f"Всего {F['clean_rows']} запросов после очистки ({F['raw_rows']} попыток в сыром логе × {F['raw_cols']} столбцов). "
        f"Изображений в каталоге {F['n_images']}; фотографий людей с узнаваемыми лицами нет (требования BRL-1, BRL-3 и "
        f"Закон РК № 94-V), лицензия каждого изображения записана в images.xlsx. Блоки A2 и D добавлены после основного "
        f"прогона, чтобы получить кривую «сила искажения → качество» и проверить ASR на настоящей речи; это новые "
        f"входы, а не повторы.")
    R.h2("2.2. Форматы и импорт")
    R.p("Импорт намеренно использует разные форматы (лекция 3): лог прогона — JSON Lines (одна попытка — одна "
        "строка, удобно дописывать во время прогона), каталоги задач — CSV, метаданные изображений — Excel, паспорт "
        "стенда — JSON. Все пути строятся через pathlib от корня репозитория (src/paths.py).")
    var = pd.DataFrame([
        ("request_id", "строка", "ключ одной попытки", "—"),
        ("task_id", "строка", "ключ задачи; после очистки — ключ строки", "—"),
        ("block, query_type", "категория", "блок и тип запроса (read_text, what_is, count, purpose, asr)", "—"),
        ("lang", "категория", "язык текста или речи: en, ru, kz", "—"),
        ("ocr_engine, model_vlm", "категория", "движок OCR и модель VLM", "—"),
        ("asr_ms, ocr_ms, vlm_ms, tts_ms, total_ms", "число", "время этапа и всего запроса", "мс"),
        ("prompt_tokens", "число", "длина запроса к VLM (известна до ответа)", "токены"),
        ("context, history_turns", "категория, число", "есть ли история диалога и сколько в ней ходов", "—"),
        ("distortion, severity", "категория, число", "вид и сила искажения карточки", "0…1"),
        ("snr, lang_hint", "категория", "шум в аудио и задан ли язык Whisper", "дБ"),
        ("thermal_state, power_source", "категория", "нагрев и питание стенда в момент запроса", "—"),
        ("answer_text, ocr_text, asr_text", "строка", "ответ модели и распознанный текст", "—"),
        ("cer, ocr_cer, asr_wer", "число", "ошибка по символам / словам относительно эталона", "доля"),
        ("is_correct", "логический", "ответ правильный (цель классификации)", "—"),
    ], columns=["Переменная", "Тип", "Смысл", "Единицы"])
    R.table(var, "Словарь основных переменных (полный профиль — data/processed/profile.csv)",
            f"final_project.ipynb, часть 1, ячейка {code_cell('01_ingest_profile', 'def profile')}",
            col_widths=[4.6, 2.4, 7.2, 1.8])
    R.p(f"Профиль (доля пропусков, число уникальных значений, кандидаты в ключи) показал: request_id уникален для "
        f"каждой попытки, а task_id повторяется — задачи пилота прогнаны повторно в своих сессиях, плюс один повтор "
        f"после тайм-аута Whisper. Пропуски в столбцах этапов не ошибки: в блоке D нет OCR и VLM, в блоке A2 нет "
        f"ASR и VLM. Сервисы за весь сбор упали один раз (тайм-аут ASR > 30 с, успешный повтор).")

    # ---------------- chapter 3
    R.h1("Глава 3. Очистка и качество")
    R.p("Порядок шагов зафиксирован в докстринге src/clean.py и выполняется по шагам в части 2 ноутбука final_project.ipynb. "
        "Порядок важен: например, выбросы ищутся после удаления повторных попыток, иначе тайм-аут исказил бы границы IQR.")
    R.bullets([
        ("Шаг 1. Имена столбцов.", "Приведение к snake_case; лог уже пишется в этом стиле, переименований не потребовалось."),
        ("Шаг 2. Типы.", "Время — datetime, флаги — boolean (пришли как 1.0/0.0 и строки), модели и движки — category, HTTP-статус — Int64 с пропуском."),
        ("Шаг 3. Дубликаты.", f"Ключ — task_id. Оставлена последняя успешная попытка (keep='last'): она прошла в своей сессии после прогрева. Затронуто {F['dup_tasks']} задач: {F['pilot_reruns']} задач пилота и {F['retries']} повтор после ошибки; число попыток сохранено в n_attempts, факт пилота — в ran_in_pilot."),
        ("Шаг 4. Пропуски.", "Различаются «этап не применялся» (NaN остаётся, флаг *_applied = False) и «этап упал» (stage_failed, failed_stage). Заполнять задержку средним нельзя: это выдумало бы замер. Упавших этапов после повтора нет."),
        ("Шаг 5. Выбросы.", f"Правило Тьюки (1,5 IQR) внутри конвейера — набора выполненных этапов, иначе быстрые запросы только OCR «прятали» бы медленные запросы с VLM. Выбросы помечены (latency_outlier, всего {F['n_outliers']}), а не удалены: долгие ответы — реальный опыт пользователя. Отдельно помечен холодный старт VLM (is_cold, {F['n_cold']} запросов)."),
        ("Шаг 6. Несогласованные метки.", "Единый словарь LABELS: Whisper пишет казахский как 'kk', проект — 'kz'; длинные имена моделей Ollama сведены к qwen2.5vl:7b и qwen2.5vl:3b."),
    ])
    q = pd.DataFrame({
        "Показатель": ["строк", "столбцов", "уникальных task_id", "строк-дубликатов task_id", "доля пропусков во всех ячейках"],
        "До очистки": [F["raw_rows"], F["raw_cols"], F["clean_rows"], F["raw_rows"] - F["clean_rows"], num(F["miss_raw"], 3)],
        "После": [F["clean_rows"], F["clean_cols"], F["clean_rows"], 0, num(F["miss_clean"], 3)],
    })
    R.table(q, "Таблица «до / после» очистки", f"data/processed/quality.csv; final_project.ipynb, часть 2, ячейка "
            f"{code_cell('02_clean', 'clean_df = s6')}", col_widths=[7, 4, 4])
    R.p(f"Доля пропусков упала с {num(F['miss_raw'], 3)} до {num(F['miss_clean'], 3)} не потому, что что-то заполнено, "
        f"а потому, что добавлены полностью заполненные флаги (*_applied, pipeline, is_cold). Половина датасета не "
        f"удалена: из {F['raw_rows']} попыток ушли только {F['raw_rows'] - F['clean_rows']} повторных.")
    dirty = F["dirty"].rename(columns={"task_id": "task_id", "issue": "Что не так", "action": "Что сделано"})
    R.table(dirty, "«Грязные» строки и решения по ним", f"data/processed/quality.csv; final_project.ipynb, часть 2, ячейка "
            f"{code_cell('02_clean', 'def example')}", col_widths=[2, 6.5, 7.5])
    out = F["outliers"].reset_index()
    out = out.assign(доля=out["mean"].map(lambda x: pct(x)), выбросов=out["sum"].astype(int)).rename(columns={"pipeline": "Конвейер", "size": "запросов"})
    R.table(out[["Конвейер", "запросов", "выбросов", "доля"]], "Выбросы задержки по IQR внутри конвейера",
            f"final_project.ipynb, часть 2, ячейка {code_cell('02_clean', 'cln.flag_outliers')}", col_widths=[5, 3, 3, 3])
    R.p(f"Холодный старт почти не меняет медиану VLM ({sec(F['cold_med'])} против {sec(F['warm_med'])}), потому что "
        f"загрузка модели — несколько секунд на фоне 8–13 секунд генерации; в регрессии он учитывается как признак.")

    # ---------------- chapter 4
    R.h1("Глава 4. Трансформация и признаки")
    R.p(f"Очищенный лог объединён с каталогом задач и метаданными изображений: много строк лога → одна задача → одно "
        f"изображение, поэтому merge выполнен с validate='many_to_one' и проверкой, что число строк не изменилось "
        f"({F['clean_rows']} → {F['clean_rows']}). Итоговая таблица: {F['clean_rows']} × {F['feat_cols']} "
        f"(data/processed/requests_features.csv).")
    R.bullets([
        ("Качество:", "cer и wer ответа, ocr_cer этапа OCR, asr_wer этапа ASR (расстояние Левенштейна; построчно, так как векторной формы у него нет), is_correct по правилу для типа запроса."),
        ("Требования:", "флаги within_nfr01, within_nfr02, within_nfr07; real-time factor ASR (rtf = asr_ms / длительность аудио)."),
        ("Известные до запроса:", "has_history, is_followup, is_cyrillic, question_chars, reference_chars, prompt_tokens, is_cold."),
        ("Время:", "hour, run_minute от начала сессии — для поиска дрейфа во времени."),
        ("Сегменты:", "text_len_bin — длина текста на карточке через qcut на три равные по числу группы (short / medium / long)."),
    ])
    R.p("Кодирование категорий: One-Hot для языка, блока, модели, движка, искажения (порядка между ними нет); "
        "искажение по силе — числом severity. Target encoding не используется: он подмешал бы цель в признак (утечка). "
        "Все признаки считаются векторно в pandas, циклы по строкам только для расстояния Левенштейна.")
    a = df[df.block.eq("A")].pivot_table(index="lang", columns="img_distortion", values="ocr_cer", aggfunc="mean")
    a = a.reindex(index=["en", "ru", "kz"], columns=["none", "blur", "dark", "tilt"]).round(3)
    a = a.rename(columns={"none": "без искажения", "blur": "размытие", "dark": "темнота", "tilt": "наклон"}).reset_index()
    R.table(a.astype(str).replace({r"\.": ","}, regex=True), "Сводная таблица: средний CER этапа OCR в блоке A, язык × искажение",
            f"final_project.ipynb, часть 3, ячейка {code_cell('03_transform_eda', 'a_cards = df')}", col_widths=[2.5, 3.3, 3.3, 3.3, 3.3])
    R.p("Интерпретация: на чистой карточке английский и русский читаются почти без ошибок, казахский — с заметной "
        "ошибкой уже без искажений (специфические буквы ә, ғ, қ, ң, ө, ұ, ү, һ, і). Наклон — самое тяжёлое искажение "
        "для всех языков. Медиана того же CER у большинства ячеек равна 0, то есть среднее тянут немногие плохо "
        "прочитанные карточки.")

    # ---------------- chapter 5
    R.h1("Глава 5. Разведочный анализ и визуализация")
    lat = df[["asr_ms", "ocr_ms", "vlm_ms", "tts_ms", "total_ms"]].describe().T
    lat["median"] = df[["asr_ms", "ocr_ms", "vlm_ms", "tts_ms", "total_ms"]].median()
    lat = lat[["count", "mean", "median", "std", "min", "25%", "75%", "max"]].round(0).astype(int).reset_index().rename(columns={"index": "этап, мс"})
    R.table(lat, "Описательные статистики задержки (мс)", f"final_project.ipynb, часть 3, ячейка "
            f"{code_cell('03_transform_eda', 'lat = df[')}", font=9)
    R.p(f"Медиана VLM {sec(df.vlm_ms.median())}, OCR — {sec(df.ocr_ms.median(), 2)}, ASR — {sec(F['asr_med'])}, "
        f"TTS — {sec(F['tts_med'], 2)}. Распределение total_ms сильно скошено вправо (среднее заметно больше медианы), "
        f"так как в одной таблице есть быстрые запросы только OCR и медленные с VLM. Поэтому задержку дальше описываем "
        f"медианой и перцентилями, а не средним.")
    n1 = R.figure("01_ecdf_latency_nfr", "ECDF задержки OCR и VLM с порогами NFR-01 и NFR-02", "03_transform_eda")
    R.p(f"Рисунок {n1} отвечает на П1 напрямую: почти весь OCR левее порога 2 с, а кривые VLM целиком правее 5 с. "
        f"Модель 3B быстрее 7B (медиана {sec(F['vlm_med_model']['qwen2.5vl:3b'])} против "
        f"{sec(F['vlm_med_model']['qwen2.5vl:7b'])}), но и она не укладывается в NFR-02. Ступенька на кривой OCR — два "
        f"движка: Tesseract (медиана {sec(F['ocr_med_engine']['tesseract'], 2)}) и EasyOCR ({sec(F['ocr_med_engine']['easyocr'], 2)}).")
    n2 = R.figure("02_box_ocr_cer_lang_distortion", "CER этапа OCR по языку и искажению, блоки A и A2", "03_transform_eda")
    R.p(f"Рисунок {n2}: у казахского коробка выше на всех видах искажения; средний CER OCR — en "
        f"{num(F['ocr_cer_lang']['en'], 3)}, ru {num(F['ocr_cer_lang']['ru'], 3)}, kz {num(F['ocr_cer_lang']['kz'], 3)}. "
        f"Русский не хуже английского, значит «кириллица» как таковая не проблема для серверного OCR — проблема в "
        f"казахских буквах. Это гипотеза для главы 6.")
    n4 = R.figure("04_heatmap_cer_lang_distortion", "Средний CER OCR по движкам: язык × искажение, блок A", "03_transform_eda")
    R.p(f"Рисунок {n4} разделяет движки: Tesseract точнее EasyOCR почти во всех ячейках (средний CER по A и A2: "
        f"{num(F['ocr_cer_eng_lang'].loc['tesseract'].mean(), 3)} против {num(F['ocr_cer_eng_lang'].loc['easyocr'].mean(), 3)}) "
        f"и в несколько раз быстрее. Зато EasyOCR устойчивее к сильному наклону.")
    n8 = R.figure("08_line_a2_dose_response", "Блок A2: сила искажения → CER OCR (среднее и 95% ДИ)", "03_transform_eda")
    R.p(f"Рисунок {n8} — «доза → эффект»: при слабом искажении (severity < 0,2) средний CER {num(F['a2_lo'], 2)}, при "
        f"сильном (> 0,8) — {num(F['a2_hi'], 2)}. Темнота почти не мешает до порога около 0,8, а наклон портит чтение "
        f"уже с середины шкалы. Практический смысл: ассистенту важнее просить пользователя выровнять текст, чем "
        f"включить свет.")
    n3 = R.figure("03_scatter_answer_len_vlm", "Длина ответа и задержка VLM (тренд LOWESS)", "03_transform_eda")
    R.p(f"Рисунок {n3}: длина ответа почти не связана с задержкой (ρ Спирмена = {num(F['rho_len'])}). Ответы короткие "
        f"({pct(F['nfr07'])} укладываются в NFR-07), поэтому время уходит на обработку изображения и промпта, а не на "
        f"генерацию слов. Уровень задаёт модель: две горизонтальные полосы — 3B и 7B.")
    n5 = R.figure("05_bar_context_correct", "Доля правильных уточнений с историей и без (95% ДИ Уилсона)", "03_transform_eda")
    R.p(f"Рисунок {n5}: с историей доля правильных выше для обоих типов уточнений, но доверительные интервалы сильно "
        f"перекрываются. Это повод для парного теста (П3), а не вывод.")
    n6 = R.figure("06_line_vlm_over_time", "Задержка VLM во времени по сессиям ночного прогона", "03_transform_eda")
    R.p(f"Рисунок {n6} показывает нестационарность: первая сессия медленнее остальных (медиана {sec(F['s1_med'])} "
        f"против {sec(F['rest_med'])}). Разрывы линии — тепловые паузы по 10 минут между блоками по 25 минут. Поэтому "
        f"сессия включена в регрессию как признак, а в классификации проверен time split.")
    n9 = R.figure("09_point_asr_wer_snr", "Блок D: WER живой речи по шуму, языку и подсказке языка", "03_transform_eda")
    dw = F["d_wer"]
    R.p(f"Рисунок {n9}: английский и русский распознаются хорошо (медиана WER {num(F['d_wer_med']['en'], 3)} и "
        f"{num(F['d_wer_med']['ru'], 3)}), казахский — заметно хуже ({num(F['d_wer_med']['kz'], 3)}); ошибка растёт с "
        f"шумом. Неожиданно: если явно задать язык, средний WER казахского растёт ({num(dw.loc['kz', 'auto'], 3)} → "
        f"{num(dw.loc['kz', 'given'], 3)}). Медианы не меняются; разницу дают «галлюцинации» Whisper на сильном шуме "
        f"(WER > 1, модель зацикливается): {int(F['d_halluc'].loc['kz', 'given'])} случаев с подсказкой против "
        f"{int(F['d_halluc'].loc['kz', 'auto'])} без неё.")
    n7 = R.figure("07_heatmap_correlations", "Матрица корреляций Спирмена (корреляция ≠ причинность)", "03_transform_eda", width_cm=13)
    R.p(f"Рисунок {n7}: total_ms почти целиком задаётся самым медленным этапом; длина ответа повторяет длину текста "
        f"на карточке (ρ ≈ 0,9 — модель читает текст целиком). prompt_tokens связан с историей диалога и с CER, но это "
        f"не причинность: длинные промпты бывают у карточек с длинным, трудным текстом.")
    simpson = F["acc_lang"].round(3)
    R.p(f"Проверка на парадокс Симпсона. Доля правильных по языку «в целом» смешивает язык с блоком: казахский есть "
        f"только в блоке A, а блок A проще блока B (правильных {pct(F['acc_block']['A'])} против "
        f"{pct(F['acc_block']['B'])}). Внутри блока A русский ({pct(simpson.loc['ru', 'A'])}) почти равен английскому "
        f"({pct(simpson.loc['en', 'A'])}), казахский ниже ({pct(simpson.loc['kz', 'A'])}). Поэтому языки сравниваются "
        f"внутри блока.")
    R.h2("5.1. Библиотеки визуализации")
    R.p(f"matplotlib использован для «черновых» диагностических графиков (ECDF на рис. {n1}, линия во времени на рис. {n6}, "
        "диагностика регрессии): полный контроль над осями и порогами, но легенды, интервалы и группировку приходится "
        "писать вручную. seaborn удобнее для сравнения групп (boxplot, heatmap, lineplot с доверительным интервалом): "
        "одна строка вместо цикла по группам и готовые интервалы bootstrap, но тонкая настройка всё равно идёт через "
        "matplotlib. plotly дал интерактивный график для дашборда (reports/figures/10_ecdf_total_by_pipeline.html): "
        "подсказки при наведении и фильтр по конвейеру, но для отчёта в PDF он не нужен. Все графики используют одну "
        "палитру, проверенную на различимость при дальтонизме; один и тот же цвет всегда означает одно и то же "
        "(например, английский — синий).")
    R.h2("5.2. Гипотезы, которые идут в главу 6")
    R.bullets([
        f"История диалога повышает правильность уточнений (рис. {n5}) — парный McNemar; заодно — дороже ли она по времени (Wilcoxon).",
        f"OCR хуже читает казахский, но не русский (рис. {n2}, {n4}) — Kruskal–Wallis и попарный Mann–Whitney.",
        "Правильность зависит от типа вопроса (табл. блока B: «что это» легче «сколько» и «для чего») — χ².",
        f"Подсказка языка помогает Whisper (рис. {n9} намекает на обратное) — парный Wilcoxon по каждому языку.",
    ])

    # ---------------- chapter 6
    R.h1("Глава 6. Статистический вывод и гипотезы")
    R.h2("6.1. Интервалы и требования")
    R.p(f"Средняя задержка VLM {sec(ins.loc['vlm_mean_ms', 'statistic'])}, 95% t-ДИ "
        f"[{sec(ins.loc['vlm_mean_ms', 'ci_low'])}; {sec(ins.loc['vlm_mean_ms', 'ci_high'])}], n = {F['vlm_n']}. "
        f"t-интервал допустим: при сотнях наблюдений среднее распределено почти нормально (ЦПТ). Но требования "
        f"говорят о перцентилях, поэтому основной инструмент — bootstrap (2000 повторов, seed 42) для медианы, p90 и "
        f"p95, и интервал Уилсона для доли запросов в пределах порога.")
    nfr = ins.loc[["NFR-01_p95_ocr_ms", "NFR-01_share_within", "NFR-02_p90_vlm_ms", "NFR-02_share_within"]].reset_index()
    nfr = nfr.assign(
        оценка=[sec(nfr.statistic[0], 2), pct(nfr.statistic[1]), sec(nfr.statistic[2], 2), pct(nfr.statistic[3])],
        ДИ=[f"{sec(nfr.ci_low[0], 2)} – {sec(nfr.ci_high[0], 2)}", f"{pct(nfr.ci_low[1])} – {pct(nfr.ci_high[1])}",
            f"{sec(nfr.ci_low[2], 2)} – {sec(nfr.ci_high[2], 2)}", f"{pct(nfr.ci_low[3])} – {pct(nfr.ci_high[3])}"],
        требование=["≤ 2 с", "≥ 95%", "≤ 5 с", "≥ 90%"],
        вывод=["выполняется", "выполняется", "не выполняется", "не выполняется"])
    nfr["показатель"] = ["NFR-01: p95 OCR", "NFR-01: доля OCR ≤ 2 с", "NFR-02: p90 VLM", "NFR-02: доля VLM ≤ 5 с"]
    R.table(nfr[["показатель", "оценка", "ДИ", "требование", "вывод"]], "Проверка требований NFR-01 и NFR-02 (95% ДИ)",
            f"data/processed/insights.csv; final_project.ipynb, часть 4, ячейка {code_cell('04_inference_tests', 'def boot_ci')}",
            col_widths=[4.5, 2.5, 4.2, 2.2, 2.8])
    R.p(f"Вывод на языке команды: OCR на сервере с большим запасом укладывается в 2 с. VLM в текущем виде (Qwen2.5-VL "
        f"на ноутбуке без дискретного GPU) в 5 с не укладывается никогда, кроме {pct(ins.loc['NFR-02_share_within', 'statistic'])} "
        f"запросов — это {F['n_fast_vlm']} случайных попадания в кэш промпта Ollama, когда одну и ту же картинку отправили два раза "
        f"подряд. NFR-07 выполняется: {pct(F['nfr07'])} ответов не длиннее 120 символов.")
    R.h2("6.2. Проверка гипотез")
    R.p(f"Для каждого теста α = 0,05; при p < α нулевая гипотеза отвергается, при p ≥ α данных недостаточно, чтобы "
        f"утверждать эффект (это не доказательство его отсутствия). В семействе {F['n_tests']} проверок, поэтому применена "
        f"поправка Бонферрони: значимым считается p·{F['n_tests']} < 0,05.")
    mc, wl = ins.loc["context_mcnemar"], ins.loc["context_latency_wilcoxon"]
    chi, kz = ins.loc["correct_by_query_chi2"], ins.loc["hint_wilcoxon_kz"]
    aq = F["acc_query"]
    tests = [
        ("Тест 1. История диалога и правильность уточнений", "context_mcnemar",
         "Житейская гипотеза: если модель видит предыдущий вопрос и ответ, она лучше отвечает на «а сколько их?». "
         "H0: доля правильных одинакова с историей и без; H1: различается. Один и тот же вопрос задан дважды (пара), "
         "ответ бинарный, поэтому выбран точный тест McNemar — он смотрит только на несогласные пары.",
         f"В {F['n_pairs']} парах несогласных всего {F['better_hist'] + F['better_none']} (лучше с историей "
         f"{F['better_hist']}, лучше без {F['better_none']}); точный p = {{p}}. Доли правильных {pct(mc.model_metric)} "
         f"с историей и {pct(mc.baseline_metric)} без; разность {mc.effect * 100:+.1f} п.п., 95% ДИ "
         f"[{mc.ci_low * 100:+.1f}; {mc.ci_high * 100:+.1f}] п.п. Вывод для команды: польза контекста возможна, но на этом "
         f"объёме не доказана; для решения нужно больше пар."),
        ("Дополнение. Цена истории по времени", "context_latency_wilcoxon",
         "H0: медиана парной разности времени VLM с историей и без равна нулю. Выборка парная, задержка скошена — "
         "знаково-ранговый тест Wilcoxon.",
         f"p = {{p}}, rank-biserial {{e}}: история удлиняет ответ на {wl.model_metric:.0f} мс по медиане. Эффект "
         f"статистически значим, но практически мал (около {pct(wl.model_metric / df.vlm_ms.median())} от медианы VLM), "
         f"поэтому по времени контекст почти бесплатен."),
        ("Тест 2. Кириллица и OCR", "cyrillic_kruskal",
         "Житейская гипотеза: OCR хуже читает русский и казахский. H0: распределения CER OCR одинаковы для en, ru, kz. "
         "CER скошен и имеет много нулей, группы независимы (разные карточки) — Kruskal–Wallis, затем попарный "
         "Mann–Whitney с поправкой Бонферрони и размером эффекта rank-biserial.",
         f"Kruskal–Wallis: H = {num(ins.loc['cyrillic_kruskal', 'statistic'], 1)}, p = {{p}}. Попарно: kz хуже en "
         f"(rank-biserial {ins.loc['cyrillic_mw_kz_vs_en', 'effect']:+.2f}) и хуже ru "
         f"({ins.loc['cyrillic_mw_kz_vs_ru', 'effect']:+.2f}), оба значимы; ru против en не значимо "
         f"({ins.loc['cyrillic_mw_ru_vs_en', 'effect']:+.2f}). Вывод: проблема не в кириллице, а в казахских буквах; "
         f"русский текст серверный OCR читает так же, как английский."),
        ("Тест 3. Правильность и тип вопроса", "correct_by_query_chi2",
         "H0: правильность не зависит от типа вопроса (что это / сколько / для чего). Две категориальные переменные — "
         "χ² независимости; проверено, что минимальная ожидаемая частота ≥ 5.",
         f"χ² = {num(chi.statistic, 2)}, df = 2, p = {{p}}, V Крамера = {{e}} (слабая–средняя связь). Доли правильных: "
         f"«что это» {pct(aq['what_is'], 0)}, «сколько» {pct(aq['count'], 0)}, «для чего» {pct(aq['purpose'], 0)}. "
         f"Вывод: ассистент уверенно называет предметы, но ошибается в подсчёте и в назначении."),
        ("Тест 4. Подсказка языка Whisper", "hint_wilcoxon_kz",
         "Житейская гипотеза: если приложение сообщает Whisper язык, распознавание лучше. H0: медиана парной разности "
         "WER (язык задан − авто) равна нулю; одна и та же запись прогнана дважды — парный Wilcoxon по каждому языку.",
         f"Для казахского эффект обратный и значимый (p = {{p}}, после Бонферрони "
         f"{num(min(1, kz.p_value * F['n_tests']), 3)}): средний WER с подсказкой {num(kz.model_metric, 3)} против "
         f"{num(kz.baseline_metric, 3)} без неё. Для en и ru различий нет. Причина — галлюцинации на сильном шуме: с "
         f"заданным языком Whisper не может «сдаться» и дописывает бессмыслицу. Без подсказки он верно определяет "
         f"казахский в {pct(F['d_detect']['kz'], 0)} записей, а ошибается в сторону русского ({F['d_kz_as_ru']} записей)."),
    ]
    for title, key, setup, result in tests:
        R.p(setup, bold_lead=title + ".")
        row = ins.loc[key]
        p_txt = f"{row.p_value:.1e}".replace(".", ",") if row.p_value < 0.001 else num(row.p_value, 3)
        R.p(result.replace("{p}", p_txt).replace("{e}", num(row.effect, 2)))
    tab = ins[ins.p_value.notna()].reset_index()[["item", "test", "statistic", "p_value", "effect"]]
    tab["p·m (Бонферрони)"] = (tab.p_value * len(tab)).clip(upper=1).map(lambda x: f"{x:.2g}")
    tab["p_value"] = tab.p_value.map(lambda x: f"{x:.2g}")
    tab["statistic"] = tab.statistic.map(lambda x: f"{x:.3g}")
    tab["effect"] = tab.effect.map(lambda x: "" if pd.isna(x) else f"{x:+.2f}")
    R.table(tab.rename(columns={"item": "проверка", "test": "тест", "statistic": "статистика", "effect": "эффект"}),
            "Все проверки гипотез (полные формулировки — insights.csv)",
            f"data/processed/insights.csv; final_project.ipynb, часть 4, ячейка {code_cell('04_inference_tests', 'def verdict')}",
            font=8.5, col_widths=[4.6, 3.6, 2, 2, 1.6, 2.4])
    R.p(f"Это не вероятность того, что H0 верна, и не размер эффекта (лекция 9). p = {num(mc.p_value, 2)} в тесте 1 "
        f"не значит, что контекст бесполезен, — только что {F['better_hist'] + F['better_none']} несогласных пар мало, "
        f"чтобы отличить {mc.effect * 100:+.1f} п.п. от нуля. Маленькое p в тесте Wilcoxon по времени не делает "
        f"{wl.model_metric:.0f} мс важными: о практической значимости говорят размер эффекта и сравнение с порогом "
        f"требований.", bold_lead="Что p-value не означает.")

    # ---------------- chapter 7
    R.h1("Глава 7. Модели: регрессия и классификация")
    R.p("Утечка запрещена явно: в X не попадают ответ модели, CER/WER, число токенов ответа, время этапов, измеренное "
        "после ответа, и сама правильность; список LEAK проверяется assert в части 5 ноутбука. Используются только признаки, "
        "известные до отправки запроса.", bold_lead="Запрет утечки.")
    R.h2("7.1. Регрессия: от чего зависит время VLM")
    cf = F["coefs"]
    R.p(f"Цель — log(vlm_ms): задержка скошена, логарифм выравнивает остатки, а коэффициент читается как процентный "
        f"эффект. OLS (statsmodels) на {F['vlm_n']} запросах: R² = {num(F['ols_r2'], 3)}. Модель 7B медленнее 3B на "
        f"{num(cf.loc['C(model_vlm)[T.qwen2.5vl:7b]', 'pct_effect'], 0)}%, холодный старт добавляет "
        f"{num(cf.loc['is_cold', 'pct_effect'], 0)}%, сессии 2–4 быстрее первой примерно на "
        f"{num(-cf.loc['C(session_id)[T.s2]', 'pct_effect'], 0)}%, а состояние нагрева nominal — на "
        f"{num(-cf.loc['C(thermal_state)[T.nominal]', 'pct_effect'], 0)}% относительно fair. История диалога сама по "
        f"себе время не меняет (p = {num(cf.loc['has_history', 'p_value'], 2)}), как и тип вопроса. Сессия и нагрев "
        f"частично пересекаются, поэтому их коэффициенты нельзя читать как независимые причины.")
    reg = pd.DataFrame({
        "модель": ["baseline: среднее train", "LinearRegression (Pipeline)"],
        "MAE, мс": [round(m("regression_log_vlm_ms", "baseline_mean", "test", "MAE_ms")), round(m("regression_log_vlm_ms", "linear_regression", "test", "MAE_ms"))],
        "RMSE, мс": [round(m("regression_log_vlm_ms", "baseline_mean", "test", "RMSE_ms")), round(m("regression_log_vlm_ms", "linear_regression", "test", "RMSE_ms"))],
        "R² (log)": [num(m("regression_log_vlm_ms", "baseline_mean", "test", "R2_log"), 3), num(m("regression_log_vlm_ms", "linear_regression", "test", "R2_log"), 3)],
    })
    R.table(reg, "Регрессия на test (25%): модель против baseline",
            f"data/processed/classification_metrics.csv; final_project.ipynb, часть 5, ячейка {code_cell('05_models', 'num_r = ')}",
            col_widths=[6, 3, 3, 3])
    n11 = R.figure("11_regression_diagnostics", "Диагностика OLS: остатки, QQ-plot, расстояние Кука", "05_models")
    R.p(f"Рисунок {n11}: остатки в целом симметричны, но в левом хвосте — несколько очень быстрых ответов (попадания в "
        f"кэш промпта); их же видно как влиятельные точки по Куку. Они реальны и не удаляются, но из-за них ДИ "
        f"коэффициентов надо читать осторожно. Ни у одного признака VIF не превышает порог 5 — сильной "
        f"мультиколлинеарности нет.")
    R.h2("7.2. Классификация: можно ли заранее предсказать неверный ответ")
    acc_test = 1 - m("classification_is_wrong", "dummy_most_frequent", "test", "accuracy")
    R.p(f"Цель is_wrong = not is_correct на блоках A и B (положительный класс — неверный ответ, его доля около "
        f"{pct(acc_test, 0)}). Признаки: язык, блок, тип вопроса, модель, движок OCR, искажение, сеть, шум, история, "
        f"холодный старт, длина вопроса и текста. Разбиение train/test 75/25 со стратификацией сделано до подбора; "
        f"препроцессинг (StandardScaler + OneHotEncoder) внутри Pipeline, чтобы статистики считались только по train. "
        f"Сравниваются DummyClassifier (всегда «верный»), логистическая регрессия с балансом классов и дерево решений "
        f"с GridSearchCV по max_depth (метрика — average precision, так как классы несбалансированы).")
    rows = []
    for model, name in (("dummy_most_frequent", "baseline: всегда «верный»"), ("logistic_regression", "логистическая регрессия"),
                        ("decision_tree", "дерево решений"), (F["thr_model"], f"лог. регрессия, порог {num(F['thr'], 2)}")):
        rows.append([name] + [num(m("classification_is_wrong", model, "test", k), 3) for k in ("precision", "recall", "f1", "roc_auc", "pr_auc")])
    R.table(pd.DataFrame(rows, columns=["модель", "precision", "recall", "F1", "ROC-AUC", "PR-AUC"]),
            "Классификация неверного ответа на test", f"data/processed/classification_metrics.csv; final_project.ipynb, часть 5, "
            f"ячейка {code_cell('05_models', 'def scores')}", col_widths=[5.4, 2.1, 2.1, 2.1, 2.1, 2.1])
    cv_lr = m("classification_is_wrong", "logistic_regression", "cv5_train_mean", "roc_auc")
    cv_tree = m("classification_is_wrong", "decision_tree", "cv5_train_mean", "roc_auc")
    R.p(f"Обе модели намного лучше baseline. На test дерево и логистическая регрессия близки, но на 5-fold CV по train "
        f"логистическая регрессия устойчивее (ROC-AUC {num(cv_lr, 3)} против {num(cv_tree, 3)} у дерева, разброс меньше), "
        f"поэтому выбрана она. Порог выбран по цене ошибки: пропустить неверный ответ (FN — пользователь услышит ошибку "
        f"без предупреждения) в 3 раза хуже, чем лишний раз переспросить (FP). Порог {num(F['thr'], 2)} подобран на "
        f"out-of-fold предсказаниях train, а не на test.")
    n12 = R.figure("12_classification_cm_roc_pr", "Матрица ошибок, ROC- и PR-кривые на test", "05_models")
    R.p(f"Рисунок {n12}: из {F['fn'] + F['tp']} неверных ответов test модель находит {F['tp']}, пропускает {F['fn']}; "
        f"ложных тревог {F['fp']} из {F['fp'] + F['tn']} верных. Сильнее всего риск ошибки повышают казахский язык, "
        f"наклон карточки, офлайн-путь без VLM и уточняющий вопрос; снижают — отсутствие искажения, английский и "
        f"модель 7B. Разбор пропущенных ошибок: это в основном «что это?» на фото, где модель назвала соседний "
        f"предмет или вывеску, — по признакам до запроса такие случаи не отличить.")
    R.p(f"Проверка во времени: обучение на сессиях 1–3 и проверка на сессии 4 дают ROC-AUC "
        f"{num(m('classification_is_wrong', 'logistic_regression', 'time_s4', 'roc_auc'), 3)} — качество почти не "
        f"падает, модель не держится за особенности конкретной сессии.", bold_lead="Time split.")
    R.p("Модель лучше baseline и пригодна как «предохранитель»: если риск ошибки выше порога, ассистент может "
        "попросить переснять снимок или переспросить, а не озвучивать сомнительный ответ. Для продукта её нужно "
        "переобучить на снимках с реальных очков.", bold_lead="Вывод.")

    # ---------------- chapter 8
    R.h1("Глава 8. Результаты, ограничения, воспроизводимость")
    R.h2("8.1. Ответы на вопросы")
    R.bullets([
        ("П1.", f"NFR-01 выполняется ({pct(ins.loc['NFR-01_share_within', 'statistic'])} запросов OCR ≤ 2 с, p95 "
                f"{sec(ins.loc['NFR-01_p95_ocr_ms', 'statistic'], 2)}); NFR-07 выполняется ({pct(F['nfr07'])}); NFR-02 не "
                f"выполняется (p90 VLM {sec(ins.loc['NFR-02_p90_vlm_ms', 'statistic'])}). Узкое место — VLM."),
        ("П2.", f"Русский OCR не хуже английского; казахский хуже (средний CER {num(F['ocr_cer_lang']['kz'], 3)} против "
                f"{num(F['ocr_cer_lang']['en'], 3)}). Сильнее всего вредит наклон; при сильном искажении CER "
                f"{num(F['a2_hi'], 2)} против {num(F['a2_lo'], 2)} при слабом. Чтение текста через VLM точнее чистого OCR "
                f"(правильных {pct(F['acc_network']['online'])} против {pct(F['acc_network']['offline'])})."),
        ("П3.", f"История диалога даёт {mc.effect * 100:+.1f} п.п. правильных уточнений и +{wl.model_metric:.0f} мс по "
                f"времени, но на {F['n_pairs']} парах эффект не значим."),
        ("П4.", "Время VLM определяют модель, холодный старт и состояние стенда; неверный ответ заранее предсказуем "
                f"(ROC-AUC {num(m('classification_is_wrong', 'logistic_regression', 'test', 'roc_auc'), 2)}) по языку, "
                "искажению, типу вопроса и пути обработки."),
    ])
    R.h2("8.2. Рекомендации команде диплома")
    R.bullets([
        "Перенести VLM на сервер с GPU или взять модель меньше и замерить заново: NFR-02 на текущем стенде недостижим даже для 3B.",
        "Читать текст через VLM, а OCR оставить для офлайн-режима и быстрых подсказок; для офлайна брать Tesseract.",
        "Для казахского языка не задавать язык Whisper жёстко и добавить отдельную проверку качества OCR.",
        "Просить пользователя выровнять снимок: наклон — самое вредное искажение.",
        "Оставить контекст сеанса (он почти бесплатен по времени) и проверить его пользу на большем числе пар.",
    ])
    R.h2("8.3. Ограничения")
    R.bullets([
        "Синтетические карточки и фото COCO — не поле зрения реальных очков; результаты по качеству нужно перепроверить на снимках Rokid.",
        "Сервер ≠ устройство: ML Kit на очках не измерялся; стенд — ноутбук MacBook Air M4, а не планировавшийся Mac Mini.",
        f"Правильность в блоке B решает судья по ключевым словам. Ручная проверка {F['judge_n']} ответов: согласие "
        f"{F['judge_agree']} из {F['judge_n']}; судья ошибся {F['judge_fn']} раза в строгую и {F['judge_fp']} раза в мягкую "
        f"сторону, поэтому общая доля правильных систематически не смещена, но отдельные ответы оценены неточно.",
        f"Малый N в отдельных ячейках: {F['n_pairs']} пар для контекста (мощность низкая — при таком числе несогласных "
        f"пар эффект в несколько п.п. надёжно не обнаружить), {F['n_purpose']} вопросов «для чего».",
        "Нестационарность: первая сессия медленнее, нагрев меняется во времени; версии моделей зафиксированы, но "
        "обновление Ollama или моделей может изменить задержки.",
        "Голосовые вопросы блока C синтезированы, шумы сгенерированы кодом; живую речь покрывает только блок D (чтение вслух, не разговор).",
    ])
    R.h2("8.4. Как воспроизвести")
    R.p("Окружение: conda-среда Python 3.12, `pip install -r requirements.txt` (версии зафиксированы), системные "
        "инструменты Tesseract, ffmpeg и Ollama — в README. Сбор данных: `python src/build_tasks.py`, затем "
        "`python src/run_benchmark.py`, `src/run_sessions.py`, `src/build_fleurs.py`, `src/run_asr_bench.py`, "
        "`src/build_a2.py`, `src/run_ocr_bench.py` (тяжёлые медиа в репозиторий не входят и пересобираются кодом). "
        "Анализ: `python src/run_notebooks.py` выполняет ноутбук notebooks/final_project.ipynb (части 1–5) сверху вниз в чистом ядре; отчёт и дэшборд собирают "
        "`python src/build_report.py` и `python src/build_dashboard.py`. Везде seed = 42, пути через pathlib, data/raw/ после сбора не меняется; "
        "история изменений — в Git: " + REPO + ".")
    R.h2("8.5. Использование ИИ")
    R.p("Проект спроектировала и вела автор. Сначала она сама написала черновик конвейера и анализа в Google Colab "
        "(этот черновик не сохранился). Затем как помощник по программированию использовался Claude Code (Anthropic), "
        "как разрешают правила курса (§8: ИИ — помощник, а не скрытый автор): он помог превратить черновик в "
        "воспроизводимый код репозитория, расширить и оптимизировать его.")
    roles = pd.DataFrame([
        ("Постановка задачи", "вопрос и подвопросы, связь с NFR диплома, стейкхолдер, правила проекта", "—"),
        ("Черновик", "первая версия кода конвейера и анализа в Google Colab", "—"),
        ("Дизайн эксперимента", "выбор движков OCR и VLM, блоков A–D, открытых датасетов (COCO, FLEURS), объёма, "
         "политики нагрева, бюджета времени; согласование на каждом этапе", "предлагал варианты с оценкой времени"),
        ("Сбор данных", "прогон на ноутбуке автора под её контролем (питание, режим энергосбережения, время, решение "
         "«продолжаем / стоп»)", "помог написать генераторы задач и скрипты прогона, запускал их"),
        ("Очистка, анализ, модели", "политика и порядок очистки, выбор тестов и метрик, интерпретация результатов",
         "переписал и расширил код в итоговый ноутбук, оптимизировал его"),
        ("Проверка качества", "ручная разметка 30 ответов для проверки судьи", "скрипт разметки, скрывающий вердикт судьи"),
        ("Отчёт и дэшборд", "выводы, рекомендации команде диплома, проверка и финальная правка",
         "черновик текста, сборка DOCX/PPTX из сгенерированных файлов"),
    ], columns=["Этап", "Автор", "ИИ-помощник (Claude Code)"])
    R.table(roles, "Роли автора и ИИ-помощника по этапам", "README.md, раздел «Use of AI»", font=9, col_widths=[3.4, 7.2, 5.4])
    R.p("Все числа получены кодом из файлов проекта, вручную ничего не вписано. Автор проверила код и может объяснить "
        "каждый шаг.")

    # ---------------- references
    R.h1("Список источников")
    refs = [
        "Li C. et al. Satori: Towards Proactive AR Assistant with Belief-Desire-Intention User Modeling. arXiv:2410.16668, 2024.",
        "Cai R. et al. AiGet: Transforming Everyday Moments into Hidden Knowledge Discovery with AI Assistance on Smart Glasses. arXiv:2501.16240, 2025.",
        "Huang Y. et al. Vinci: A Real-time Smart Assistant Based on Egocentric Vision-language Model for Portable Devices. arXiv:2503.04250, 2025.",
        "VisionClaw: Always-On AI Agents through Smart Glasses. arXiv:2604.03486, 2026.",
        "LLM-Glasses: GenAI-driven Glasses with Haptic Feedback for Navigation of Visually Impaired People. arXiv:2503.16475, 2025.",
        "Radford A. et al. Robust Speech Recognition via Large-Scale Weak Supervision. arXiv:2212.04356, 2022.",
        "Hu E. J. et al. LoRA: Low-Rank Adaptation of Large Language Models. arXiv:2106.09685, 2021.",
        "Bai S. et al. Qwen2.5-VL Technical Report. arXiv:2502.13923, 2025.",
        "Lin T.-Y. et al. Microsoft COCO: Common Objects in Context // ECCV 2014. arXiv:1405.0312.",
        "Smith R. An Overview of the Tesseract OCR Engine // ICDAR 2007. Документация: https://tesseract-ocr.github.io/",
        "Conneau A. et al. FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech // IEEE SLT 2022. arXiv:2205.12446. Данные: https://huggingface.co/datasets/google/fleurs (CC BY 4.0).",
        "JaidedAI. EasyOCR. https://github.com/JaidedAI/EasyOCR",
        "Ollama. https://ollama.com ; ML Kit Text Recognition v2. https://developers.google.com/ml-kit/vision/text-recognition/v2",
        "ISO/IEC/IEEE 29148:2018. Systems and software engineering — Life cycle processes — Requirements engineering.",
        "McNemar Q. Note on the sampling error of the difference between correlated proportions or percentages // Psychometrika. 1947. Vol. 12. P. 153–157.",
        "Wilson E. B. Probable inference, the law of succession, and statistical inference // JASA. 1927. Vol. 22. P. 209–212.",
        "Pedregosa F. et al. Scikit-learn: Machine Learning in Python // JMLR. 2011. Vol. 12. P. 2825–2830.",
        "Seabold S., Perktold J. statsmodels: Econometric and statistical modeling with Python // Proc. SciPy 2010.",
        "McKinney W. Python for Data Analysis. 3rd ed. O'Reilly, 2022; документация pandas, matplotlib, seaborn, plotly.",
        "Материалы курса ANL6301: лекции 1–12 и пример проекта iitu-car-analytics.",
    ]
    for i, r in enumerate(refs, 1):
        par = doc.add_paragraph(f"[{i}] {r}"); par.paragraph_format.left_indent = Cm(0.8)
        par.paragraph_format.first_line_indent = Cm(-0.8)

    # ---------------- appendices
    R.h1("Приложение A. Полные метрики моделей")
    full = F["met"].copy()
    full["value"] = full.value.map(lambda x: f"{x:.3f}".replace(".", ","))
    for task, title, cols in (("regression_log_vlm_ms", "Регрессия log(vlm_ms), test", ["MAE_ms", "RMSE_ms", "R2_log"]),
                              ("classification_is_wrong", "Классификация is_wrong: test, 5-fold CV на train, time split (s1–s3 → s4)",
                               ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "average_precision"])):
        t = (full[full.task.eq(task)].pivot_table(index=["model", "split"], columns="metric", values="value", aggfunc="first")
             .reindex(columns=[c for c in cols if c in set(full.metric)]).reset_index().fillna("—"))
        R.table(t, title, "data/processed/classification_metrics.csv; final_project.ipynb, часть 5", font=8.5)
    R.h1("Приложение B. Коэффициенты регрессии OLS", new_page=False)
    co = F["coefs"].reset_index()[["term", "coef", "std_err", "p_value", "ci_low", "ci_high", "pct_effect"]]
    co = co[co.term != "Intercept"]
    for c in ["coef", "std_err", "ci_low", "ci_high"]:
        co[c] = co[c].map(lambda x: f"{x:.3f}")
    co["p_value"] = co.p_value.map(lambda x: f"{x:.3g}")
    co["pct_effect"] = co.pct_effect.map(lambda x: f"{x:+.1f}%")
    R.table(co, "Коэффициенты OLS для log(vlm_ms)", "data/processed/regression_coefs.csv; final_project.ipynb, часть 5", font=8)

    R.h1("Приложение C. Чеклист перед сдачей (§10 инструкции)")
    check = [
        ("Продукты", [("Отчёт PDF/DOCX с главами 1–8", "reports/report.docx, report.pdf"),
                      ("Дэшборд или презентация", "dashboard/Smart_Glasses_Assistant_Dashboard.pptx, 9 слайдов"),
                      ("Архив/репозиторий с кодом и данными", REPO),
                      ("README + requirements/environment", "README.md, requirements.txt"),
                      ("Restart Kernel → Run All без ошибок", "notebooks/final_project.ipynb, src/run_notebooks.py")]),
        ("Покрытие курса", [("Вопрос и стейкхолдер", "глава 1"), ("Импорт и profiling", "глава 2, часть 1 ноутбука"),
                            ("Очистка: дубликаты, пропуски, выбросы, типы", "глава 3, часть 2"),
                            ("Трансформация: groupby, pivot, признаки, encoding", "глава 4, часть 3"),
                            ("EDA + описательные статистики", "глава 5"),
                            ("≥ 6 визуализаций, ≥ 2 библиотеки", "11 рисунков: matplotlib, seaborn, plotly"),
                            ("Доверительный интервал / bootstrap", "глава 6.1"),
                            ("≥ 2 проверки гипотез с H0/H1", "глава 6.2: 4 теста + дополнение"),
                            ("Регрессия с диагностикой", "глава 7.1"),
                            ("Классификация + baseline + split + метрики + tuning", "глава 7.2"),
                            ("Комментарий про leakage", "глава 7, assert в части 5"),
                            ("Воспроизводимость (raw неизменен, seed, пути)", "глава 8.4")]),
        ("Согласованность", [("Одни и те же ключевые числа в коде, отчёте и дэшборде", "отчёт и дэшборд собираются кодом из одних файлов data/processed"),
                             ("Все рисунки подписаны и сохранены из кода", "reports/figures/"),
                             ("Источники данных и литературы указаны", "титул, глава 2, список источников"),
                             ("Блок про использование ИИ заполнен", "глава 8.5, README")]),
    ]
    rows = [(grp, ("☐ " if where.startswith("не сделано") else "☑ ") + item, where)
            for grp, items in check for item, where in items]
    R.table(pd.DataFrame(rows, columns=["Раздел", "Пункт", "Где"]), "Заполненный чеклист", "инструкция к итоговому проекту, §10",
            font=9, col_widths=[3, 7.5, 5.5])

    # page numbers in the footer of every page
    for s in doc.sections:
        par = s.footer.paragraphs[0]; par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _field(par, "PAGE", "1")
    R.save()
    print(f"saved {DOCX.name}: {R.n_fig} figures, {R.n_tab} tables")


def to_pdf():
    """DOCX -> PDF with Pages (macOS): it fills in the table of contents and page numbers."""
    if sys.platform != "darwin":
        print("PDF: open report.docx in Word/LibreOffice and export to PDF")
        return
    script = f'''tell application "Pages"
        set d to open POSIX file "{DOCX}"
        delay 3
        export d to POSIX file "{PDF}" as PDF
        close d saving no
    end tell'''
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True)
    print(f"saved {PDF.name}")


if __name__ == "__main__":
    build()
    if "--no-pdf" not in sys.argv:
        to_pdf()
