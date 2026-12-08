# RushPlan ⚡
**Smart rescheduling when urgent orders arrive.** A web app for the thesis *AI-Driven Production Planning and Scheduling Simulator*.

Works on phone, tablet and laptop. Available in English and Arabic, and follows the device's light or dark mode.

## What it does
| Page | What you can do |
|---|---|
| ⚡ Urgent order | Make any order urgent at any moment; compare EDD, FIFO, SPT, Least Slack, Critical Ratio, ATC, priority-first and the Rolling CP-SAT optimizer from the same factory state. Plain-language explanation, charts, factory map, animated replay, PDF report. |
| ✅ Accept order? | Enter a new customer order: get the earliest date you can safely promise (nobody else delayed), the fastest possible date, and who would pay for rushing it. Solved with CP-SAT and proven optimal. |
| 🔧 What-if | Add one machine to a stage or split a big order into two lots; compare before and after. |
| 🗺️ Explorer | All 944 thesis scenarios on one grid; tap a square to open it. |
| 🎓 Research | The verified thesis results, including the four ML models. |
| 📂 Data | Import orders from any Excel/CSV or an SAP export (columns recognised automatically); edit orders, machines and products; load a full dataset ZIP. |

## Ways to use it
| Way | Guide |
|---|---|
| **Web link** (Streamlit Community Cloud) | `HOW_TO_PUBLISH_ONLINE.md` |
| **On a laptop** | Double-click `Start_RushPlan_Windows.bat` or `Start_RushPlan_Mac.command` (Python 3.10–3.13) |
| **Developer** | `pip install -r requirements.txt`, then `streamlit run app.py` |

## Files
| File | Role |
|---|---|
| `app.py` | App shell: navigation, shared data |
| `page_*.py` | One file per page |
| `engine.py` | Runs scenarios, checks every schedule, KPIs; the "Accept order?" optimizer |
| `mai_sim.py` | Validated simulator, CP-SAT planner, schedule checker and priority rules, copied verbatim from the thesis notebook (regenerate with `make_mai_sim.py`) |
| `data_io.py` | Reading, checking and writing data; smart import (any column names, SAP exports); machine/product editing; what-if changes |
| `charts.py`, `report.py`, `insights.py`, `ui.py` | Charts, PDF report, plain-language explanations, look and feel |
| `i18n.py`, `i18n_ar.py` | English / Arabic text |
| `thesis_results/` | Saved thesis result files shown on the Research and Explorer pages |
| `data/` | Original dataset: Tarigan, M. (2025), *Data for Flexible Packaging Scheduling*, Mendeley Data, DOI 10.17632/h66hb89k6z.1 |
| `tests/test_regression.py` | Confirms the app reproduces the saved thesis results (`python tests/test_regression.py`) |

## Validity
The scheduling code is copied unchanged from the thesis notebook, and `tests/test_regression.py` confirms that the app reproduces the saved thesis results, including after importing the data as an SAP-style export.
