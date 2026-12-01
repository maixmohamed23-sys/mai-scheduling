# Mai Scheduling Simulator

A web app for the thesis *AI-Driven Production Planning and Scheduling Simulator*. Choose an order that becomes urgent and when it arrives, compare up to 8 scheduling methods, and see the KPIs, machine activity, order timelines and a PDF report. You can also upload or edit your own order data.

## Three ways to use it
| Way | What you need | Guide |
|---|---|---|
| **Permanent web link** (free) | GitHub account + Streamlit Community Cloud | `HOW_TO_PUBLISH_ONLINE.md` |
| **On your laptop** | Python 3.10–3.13 | Double-click `Start_Mai_App_Windows.bat` (Windows) or `Start_Mai_App_Mac.command` (Mac) |
| **Developer** | Python | `pip install -r requirements.txt` then `streamlit run app.py` |

## Files
| File | Role |
|---|---|
| `app.py` | The app: Run a scenario, Data, About |
| `engine.py` | Runs a scenario through the simulator, checks every schedule, computes KPIs |
| `mai_sim.py` | Validated simulator, CP-SAT planner, schedule checker and priority rules, copied verbatim from the thesis notebook (regenerate with `make_mai_sim.py`) |
| `data_io.py` | Reads, checks and writes order data in the original format |
| `charts.py`, `report.py` | Interactive charts and the PDF report |
| `data/` | Original dataset: Tarigan, M. (2025), *Data for Flexible Packaging Scheduling*, Mendeley Data, DOI 10.17632/h66hb89k6z.1 |
| `tests/test_regression.py` | Confirms the app reproduces the saved thesis results (`python tests/test_regression.py`) |
| `.streamlit/config.toml` | Colours and settings |
