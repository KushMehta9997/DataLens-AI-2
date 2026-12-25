# DataLens AI 2.0
**Raw data. Clear decisions.** A local-first analytics and automated data preparation workspace for CSV datasets.

DataLens has two independent workflows: **Explore & Understand**, a guided four-step analysis interface, and **Prepare & Transform**, a guided five-step goal-aware preparation pipeline with human-reviewed features and reproducible export. It does not require a Gemini key for core analytics.

## Interface preview

Actual browser captures of the current black, white and electric blue interface using the included synthetic retail demo. The interface includes a cinematic welcome screen with a procedural animated data sculpture, seamless page and stage transitions, animated stage progress and visible request loading states, interactive charts, accessible controls, responsive spacing and concise, actionable findings.

![DataLens cinematic welcome page](docs/screenshots/landing.png)

![Explore & Understand visual analysis](docs/screenshots/analysis.png)

![Plain-language findings](docs/screenshots/analysis-insights.png)

![Feature review and editable recommendations](docs/screenshots/feature-review.png)

![Before and after validation](docs/screenshots/validation.png)

![Dedicated download center](docs/screenshots/export.png)

## Quick start (Windows)
On the completed local build, double-click **Start-DataLens.cmd**. It checks for the local server, starts it when necessary, and opens the browser at `http://127.0.0.1:8765`. Stop a newly started server with Ctrl+C in its console.

For a fresh checkout, install Python 3.10+ and Node.js 20.19+ or 22+. Open the folder in VS Code and run:
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
.venv\Scripts\python.exe -m uvicorn datalens.main:app --app-dir backend --host 127.0.0.1 --port 8765 --no-access-log
```
Open http://127.0.0.1:8765. Click **Enter workspace**, then **Try sample data** to use the built-in synthetic retail dataset, or upload your own CSV. A copy of the demo input is in `samples/retail_demo.csv`. For frontend development, start the backend as above and run `npm run dev` from the frontend folder.

## Features

### A — Instant analysis
- Robust CSV parsing with field, row, and size limits.
- Data dictionary, inferred schema, summary metrics, missingness, repeated rows, statistical summaries, IQR outlier flags and numeric correlations.
- Evidence-based findings and actionable observations.
- Responsive interactive Plotly histograms, bar charts, trend lines, scatter plots, box plots and correlation heatmaps, with a custom chart builder.
- Read-only source preview, searchable column report and optional Gemini interpretation.

### B — Automated preparation
1. Choose a business analytics or machine-learning objective.
2. Configure optional duplicate removal, missing-value handling, outlier caps and numeric scaling.
3. In ML mode, select the target and validation split. Random splits group identical records together when duplicates are retained; chronological splits keep equal timestamps together.
4. Generate statistical recommendations on fit data. Features are classified as Recommended, Optional or Excluded with reasons, missingness, potential target proxies and training-only mutual information when applicable. Automatic engineering includes date components, text length, missing indicators and optional skew-reducing log features.
5. Review recommendations, include or exclude individual fields, search/filter, reset or undo selections. No modifications are made to the original input.
6. Apply the reviewed recipe: train-fitted numeric imputation, optional clipping and scaling, and bounded categorical one-hot encoding with separate missing/other buckets. Business mode keeps data readable.
7. Compare input/output shape and completeness, inspect the transformation audit and preview the result.
8. Download the cleaned CSV, reusable recipe JSON, quality report, separate training/test files in ML mode, or a ZIP with all outputs plus a standalone `apply_recipe.py`.
9. Generate local business/ML recommendations, export the insights report, and optionally request Gemini interpretation.

**ML safety:** The test set never fits preprocessing parameters or supervised feature scores. The label is preserved separately from input features. Feature scoring and high-association flags are heuristics; only domain review can establish prediction-time availability. A cleaned CSV is not a trained ML model or a performance claim.

## Architecture
```mermaid
flowchart LR
 U[CSV upload or demo] --> P[Local FastAPI session]
 P --> E[Schema and statistical engine]
 E --> A[Workflow A: charts and findings]
 E --> G[Workflow B: goal and split]
 G --> R[Feature recommendations]
 R --> H[Human review]
 H --> F[Fit transformation recipe]
 F --> T[Transform and validate]
 T --> O[CSV / train-test / ZIP / quality report]
 T --> I[Evidence-based insights]
 A -. Optional consent .-> GEM[Gemini: redacted metrics only]
 I -. Optional consent .-> GEM
```

## Technical stack
| Layer | Technology |
|---|---|
| Web interface | React, TypeScript, Vite |
| UI and visualizations | Responsive custom CSS, procedural Canvas 2D projection, View Transitions API, Lucide, Plotly.js |
| API | FastAPI, Uvicorn, Pydantic |
| Statistics and preprocessing | Pandas, NumPy, scikit-learn |
| Optional intelligence | Gemini API via HTTPX |
| Verification | pytest, FastAPI test client, browser testing |
| Dev environment | Python, Node, VS Code, Git |

## Verified demo
The built-in synthetic retail dataset has 242 rows, 14 fields, 72 recognized missing cells and 2 exact duplicates. In the browser, enabling duplicate removal and adding the optional order identifier produced 240 rows and 15 selected/derived columns with no remaining recognized blank cells, and the cleaned CSV downloaded successfully. Local business findings quantified segment concentration and preparation impact. The automated test suite covers chart types, malformed CSVs, exact-duplicate grouping, train-only fitting, potential target leakage, portable recipe reproduction, unseen category handling, real multipart upload, stale plans, exports, Gemini consent/redaction and cross-origin rejection.

## Repository layout
```
backend/
  datalens/
    main.py           # FastAPI sessions, API routes, exports
    profile.py        # CSV parsing, inference, quality, charts
    pipeline.py       # goal-aware feature review, splits, fit and transformation
    recipe.py         # portable data-only recipe executor
    insights.py       # deterministic findings and optional Gemini
    sample.py         # reproducible synthetic dataset
  tests/test_core.py  # automated integration and unit tests
frontend/
  src/                # React UI and responsive design
  package.json        # UI dependencies
docs/architecture.md
samples/retail_demo.csv
run.ps1
Start-DataLens.cmd
launch.py
requirements.txt
.env.example
```

## Gemini (optional)
Copy `.env.example` to a local `.env` file and set `GEMINI_API_KEY` using your own key. Change `GEMINI_MODEL` if your available model differs. Do not commit the `.env` file. Restart the local backend. In the insight UI, explicitly enable the permission to send redacted metrics and click **Ask Gemini**. The API call never includes raw rows, column names, categorical values, file names or target labels. Data-dependent aggregate counts can still be sensitive, so only enable it for data you have permission to summarize externally. Gemini's output is advisory, never executed. If the key is absent or a request fails, local insights remain available. Live authenticated Gemini access is not required for the tests; the optional request is tested with a simulated HTTP response.

## Privacy and limits
DataLens is a **single-user local application** bound to loopback; it is not configured for public deployment or multi-user authorization. CSV uploads up to 25 MB, 100,000 rows and 120 columns. Outputs are capped at 500 columns and 4 million cells. Sessions stay in memory, expire after 45 minutes of inactivity and are cleared periodically; users can explicitly clear a session. Exported recipes can contain fitted statistics and category vocabularies, so keep them private if sensitive. No uploaded CSV is written to the project by the server or overwritten. CSV text likely to be interpreted as a spreadsheet formula is escaped on export. Inputs and inference are heuristic; validate domain-specific constraints before making decisions. Do not expose the local server publicly without adding suitable authentication, isolation, storage policies and resource controls.

## Reproduce exported preprocessing
Extract the pipeline ZIP and use:
```powershell
python apply_recipe.py recipe.json new_input.csv transformed.csv --no-target
```
This applies the saved rules and category vocabulary without independently refitting. It requires pandas and numpy. Use separate train/test exports for model training. Never treat the combined cleaned export as an untouched test set.

## Run tests
```powershell
.venv\Scripts\python.exe -m pytest -q
cd frontend
npm run build
```
The proof-of-concept intentionally avoids chatbot sprawl, unbounded model execution, and unsupported claims. It prioritizes transparent, repeatable analytics and user-controlled preparation.

