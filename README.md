# Context-Aware AI Assistant for Smart Glasses

Final Project — ANL6301 Introduction to Data Science  
International Information Technology University (IITU), 2026

## Authors

- Makpyr Marua
- Makpyr Alua
- Toktarbay Adilet

**Group:** IT2-2306  
**Contact:** toktarbayadik@gmail.com

## 1. Project Overview

This project presents an experimental evaluation of a context-aware AI assistant for Rokid smart glasses.

Our main objective is to investigate the performance, accuracy, and response time of an intelligent assistant that combines speech recognition, optical character recognition, vision-language models, and text-to-speech technologies.

The project is related to our diploma research and focuses on identifying system limitations and opportunities for further improvement through data analysis, statistical methods, and machine learning.

## 2. Research Objectives

- Evaluate the response time of individual system components.
- Analyze OCR accuracy across English, Russian, and Kazakh languages.
- Investigate the impact of image distortion on recognition quality.
- Evaluate the effectiveness of dialogue history in follow-up questions.
- Predict VLM response latency using regression models.
- Predict incorrect responses using classification models.
- Identify system bottlenecks and provide recommendations.

## 3. System Architecture

```mermaid
flowchart TD
    Q1[Voice question] --> ASR[ASR - Whisper]
    Q2[Text question] --> QT[Question text]
    ASR --> QT
    IMG[Camera image] --> VLM
    QT --> VLM[VLM - Qwen2.5-VL]
    HIST[Dialogue history] -.->|follow-up questions| VLM
    IMG --> OCR[OCR - Tesseract / EasyOCR]
    VLM -->|online answer| TTS[TTS]
    OCR -->|offline answer: recognized text| TTS
    TTS --> OUT[Spoken answer]
```

The executed stages depend on the request type. Some requests use only ASR or OCR without involving the VLM.

### Technologies

| Component | Technology |
|---|---|
| ASR | Whisper Large V3 Turbo |
| OCR | Tesseract, EasyOCR |
| VLM | Qwen2.5-VL 3B and 7B |
| Data Processing | Pandas, NumPy |
| Visualization | Matplotlib, Seaborn |
| Statistical Analysis | SciPy, Statsmodels |
| Machine Learning | Scikit-learn |
| Environment | Python, Jupyter Notebook |

## 4. Dataset

The dataset was collected through experimental requests to the assistant's server-side components.

Each observation represents one experimental request after data cleaning.

| Parameter | Value |
|---|---:|
| Raw observations | 4,997 |
| Observations after cleaning | 4,965 |
| Original features | 35 |
| Features after cleaning | 46 |
| Final features | 115 |
| Supported languages | English, Russian, Kazakh |

### Experimental Blocks

| Block | Description | Requests |
|---|---|---:|
| A | Text recognition and image distortion | 576 |
| A2 | OCR and distortion severity | 2,160 |
| B | Object recognition and dialogue context | 405 |
| D | Speech recognition using real audio | 1,824 |
| Total | | 4,965 |

Block C evaluates speech input under different noise conditions; it has no separate requests, because part of the Block A and B requests start from a spoken question.

### Data Sources

- Custom-generated text cards
- COCO 2017 image dataset
- Google FLEURS speech dataset
- Experimental system logs
- Generated audio noise and image distortions

The original experimental data is stored in `data/raw/`, while processed data is stored in `data/processed/`.

## 5. Data Preprocessing

We performed the following preprocessing steps:

1. Standardization of column names.
2. Conversion of data types.
3. Identification and removal of duplicate attempts.
4. Analysis of missing values.
5. Detection of latency outliers using the IQR method.
6. Standardization of categorical labels.
7. Integration of experimental logs and metadata.

Missing values associated with unused pipeline stages were preserved because they represent the actual experimental configuration.

Latency outliers were identified and marked rather than removed, as they reflect real system behavior.

## 6. Feature Engineering

Additional features were created to evaluate system performance and recognition quality.

The main engineered features include:

- Character Error Rate (CER)
- Word Error Rate (WER)
- Response correctness
- Pipeline latency
- Dialogue history indicators
- Image distortion severity
- Language indicators
- Cold-start indicators
- Non-functional requirement compliance
- Request and prompt characteristics

Categorical features were encoded using One-Hot Encoding where required.

Features containing information available only after request execution were excluded from predictive models to prevent data leakage.

## 7. Exploratory Data Analysis

We performed exploratory data analysis to understand the relationships between experimental conditions and system performance.

The analysis includes:

- Latency distributions
- OCR accuracy across languages
- Comparison of OCR engines
- Impact of image distortions
- ASR performance under different noise conditions
- VLM performance comparison
- Dialogue history effectiveness
- Analysis of outliers
- Feature relationships

All visualizations and statistical results are available in the main Jupyter Notebook.

## 8. Statistical Analysis

We applied statistical methods to evaluate our research hypotheses and determine whether observed differences were statistically significant.

### Statistical Methods

- Bootstrap confidence intervals
- Wilson confidence intervals
- Student's t-based confidence intervals
- McNemar test
- Wilcoxon signed-rank test
- Kruskal–Wallis test
- Mann–Whitney U test
- Chi-square test
- Bonferroni correction

The significance level was set to 0.05.

## 9. Machine Learning

Two predictive tasks were investigated.

### Regression

The regression task focuses on predicting VLM response latency using features available before request execution.

The main evaluation metrics include:

- Mean Absolute Error (MAE)
- Root Mean Squared Error (RMSE)
- Coefficient of Determination (R²)

### Classification

The classification task focuses on identifying requests that are likely to produce incorrect responses.

The evaluation metrics include:

- Accuracy
- Precision
- Recall
- F1-score
- ROC-AUC

Baseline models were used to evaluate the effectiveness of the trained models.

## 10. Key Results

| Metric | Result |
|---|---:|
| Total analyzed requests | 4,965 |
| OCR requests completed within 2 seconds | 99.8% |
| Median OCR latency | 0.54 s |
| Median ASR latency | 2.49 s |
| Median VLM latency | 12.31 s |
| VLM latency (90th percentile) | 17.46 s |
| Dialogue history improvement | +4.4 percentage points |
| Linear regression MAE | 1,103 ms |
| Logistic regression ROC-AUC | 0.848 |
| Classification baseline ROC-AUC | 0.500 |

### Main Findings

- OCR satisfies the specified latency requirement.
- VLM is the main performance bottleneck.
- Kazakh text recognition requires further improvement.
- Image distortion significantly affects recognition quality.
- Dialogue history shows a positive improvement, although the observed difference is not statistically significant.
- Machine learning can help identify requests with a higher probability of producing incorrect responses.

## 11. Recommendations

Based on our experimental results, we recommend:

- Optimizing VLM inference latency.
- Improving Kazakh-language OCR support.
- Selecting OCR engines according to input conditions.
- Improving image preprocessing before recognition.
- Using predictive models to identify potentially incorrect responses.
- Conducting additional experiments on dialogue context.
- Evaluating the system directly on smart glasses in future research.

## 12. Repository Structure

```text
final-project-makpyr/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/
│   ├── final_project.ipynb
│   ├── 01_ingest_profile.ipynb
│   ├── 02_clean.ipynb
│   ├── 03_transform_eda.ipynb
│   ├── 04_inference_tests.ipynb
│   └── 05_models.ipynb
├── src/
├── tools/
├── reports/
│   ├── figures/
│   ├── report.pdf
│   ├── report.docx
│   └── summary.md
├── dashboard/
├── requirements.txt
└── README.md
```

## 13. Installation and Reproducibility

Clone the repository:

```bash
git clone https://github.com/marua-git/final-project-makpyr.git
cd final-project-makpyr
```

Create a virtual environment (tested with Python 3.12 on macOS):

```bash
python -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the analysis:

```bash
python src/run_notebooks.py
```

Alternatively, open:

```text
notebooks/final_project.ipynb
```

Execute all notebook cells using Restart Kernel and Run All.

The random seed is fixed at 42 to support reproducibility.

Detailed experimental configurations, software versions, and hardware information are stored in:

```text
data/raw/bench_passport.json
```

The repository contains collected experimental logs. Repeating the original data collection requires the corresponding local services and input datasets.

## 14. Project Deliverables

- [Jupyter Notebook](notebooks/final_project.ipynb)
- [Final Report](reports/report.pdf)
- [Results Summary](reports/summary.md)
- [Dashboard](dashboard/Smart_Glasses_Assistant_Dashboard.pptx)

## 15. Limitations

The experiments evaluate the server-side implementation of the assistant.

The following aspects remain outside the scope of this research:

- Direct evaluation on smart glasses
- Energy consumption
- User experience evaluation
- Speech synthesis quality
- Model fine-tuning

The dialogue history experiment is limited to 135 paired observations. Additional experiments are required to obtain stronger statistical evidence.

## 16. AI Assistance

Claude Code was used as a programming assistant to support code development, debugging, and optimization.

AI tools also assisted with drafting and editing the report text. The project team reviewed the analysis, experimental results, interpretations, and final conclusions.

All numerical results are based on experimental data and computations performed in the project.

## 17. References

### Research Publications

1. https://doi.org/10.1145/3613904.3642230
2. https://arxiv.org/abs/2410.16668
3. https://arxiv.org/abs/2501.16240
4. https://arxiv.org/abs/2503.04250
5. https://arxiv.org/abs/2506.16008
6. https://arxiv.org/abs/2511.00730
7. https://arxiv.org/abs/2510.14359
8. https://arxiv.org/abs/2604.03486
9. https://arxiv.org/abs/2604.08062
10. https://arxiv.org/abs/2212.04356
11. https://arxiv.org/abs/2106.09685
12. https://arxiv.org/abs/2503.16475
13. https://aminer.org/pub/619b86281c45e57ce92a5715

### Datasets and Technical Resources

- [COCO Dataset](https://cocodataset.org/)
- [Google FLEURS](https://huggingface.co/datasets/google/fleurs)
- [OpenAI Whisper](https://github.com/openai/whisper)
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
- [EasyOCR](https://github.com/JaidedAI/EasyOCR)
- [Qwen2.5-VL](https://github.com/QwenLM/Qwen2.5-VL)
- [Scikit-learn](https://scikit-learn.org/)
- [SciPy](https://scipy.org/)
- [Statsmodels](https://www.statsmodels.org/)

---

International Information Technology University  
Almaty, Kazakhstan — 2026
