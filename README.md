# Zippto Night Owl: does midnight delivery pay?

**Live dashboard:** https://zippto-night-owl-n9ekupoaeabv59gpyvwho5.streamlit.app/

**Report (CFO memo on page 1):** [report.pdf](report.pdf)

**The 12 answers and queries:** [ANSWERS.md](ANSWERS.md)

## Result
Night orders (00:00-04:00 IST) lose ₹21.52 each against ₹97.17 profit per day order. Free delivery raised night orders
14.85% over 8 weeks, but the lift fell from 37% in week 1 to 0% in week 8. Recommendation: charge the fee again, keep
Bengaluru and Mumbai, and trial 2 night stores in Gurugram and Hyderabad with a close-down rule.

## Files
| Path | What it is |
|---|---|
| `sql/01_clean.sql` | Cleaning and margin model (DuckDB) |
| `sql/02_questions.sql` | The 12 questions |
| `run.py` | Runs the SQL, integrity checks, then the experiment code |
| `analysis/experiment.py` | Experiment readout, store plan, forecast |
| `analysis/build_report.py` | Builds `report.pdf` |
| `app.py` | Streamlit dashboard, including "Ask the data" |
| `data/`, `outputs/` | Cleaned data and result tables used by the dashboard |

## Reproduce
Unzip the competition dataset into `raw/`, then:

    pip install -r requirements-analysis.txt
    python run.py
    python analysis/build_report.py
    streamlit run app.py
**Live dashboard:** PASTE_STREAMLIT_LINK_HERE
**Report (CFO memo on page 1):** [report.pdf](report.pdf)
**The 12 answers and queries:** [ANSWERS.md](ANSWERS.md)

## Result
Night orders (00:00-04:00 IST) lose ₹21.52 each against ₹97.17 profit per day order. Free delivery raised night orders
14.85% over 8 weeks, but the lift fell from 37% in week 1 to 0% in week 8. Recommendation: charge the fee again, keep
Bengaluru and Mumbai, and trial 2 night stores in Gurugram and Hyderabad with a close-down rule.

## Files
| Path | What it is |
|---|---|
| `sql/01_clean.sql` | Cleaning and margin model (DuckDB) |
| `sql/02_questions.sql` | The 12 questions |
| `run.py` | Runs the SQL, integrity checks, then the experiment code |
| `analysis/experiment.py` | Experiment readout, store plan, forecast |
| `analysis/build_report.py` | Builds `report.pdf` |
| `app.py` | Streamlit dashboard, including "Ask the data" |
| `data/`, `outputs/` | Cleaned data and result tables used by the dashboard |

## Reproduce
Unzip the competition dataset into `raw/`, then:

    pip install -r requirements-analysis.txt
    python run.py
    python analysis/build_report.py
    streamlit run app.py
