# DataLens design and data flow

## Data handling
Raw CSV bytes are parsed with strict header/row-length validation, delimiter and encoding inference. Values are retained as strings until type profiling. The application has an in-memory, local-only session registry (maximum four sessions, 45-minute inactivity expiration with periodic cleanup). A Clear Session action deletes its data. Large uploads/output dimensions are bounded. Only explicit export creates a file on the user's computer.

## Workflow A
CSV → parsed immutable frame → inferred schema → descriptive statistics, IQR flags, missingness, duplicate count and correlations → recommended and user-configurable chart specifications. The React interface renders chart data using Plotly.js. Original values are never modified.

## Workflow B
The configuration (business vs. ML, target, split, toggles) determines a deterministic plan. ML first separates train/test (grouping identical rows in random split when duplicates are preserved). Training-only type inference, MI scores, potential target proxies and numeric redundancy produce recommended, optional or excluded candidates. The user approves or overrides the plan. Processing fits reusable medians, clipping fences, category vocabulary and optional scaling to training rows (all eligible rows for business analysis). The recipe then transforms both sets consistently; unknown category and missing buckets are explicit. CSV and JSON/ZIP outputs are local. The fitted recipe can be reused without a server.

## AI
Deterministic local findings are always available. The optional Gemini call is a separate interpretation step, after explicit consent, with only redacted aggregate counts, data types and percentages. Headers, cell values, category labels, uploaded names and raw records do not cross the API boundary. The key is stored only in local environment variables. Output suggestions must reference known evidence identifiers; domain interpretation still needs human review. A missing key, quota failure or malformed response falls back to local insights.

## UI
High-contrast black (#08090d), white, and electric blue (#69a6ff). A dedicated welcome page precedes the CSV workspace. A procedural, pointer-responsive 3D-style data sculpture is drawn with Canvas, and the View Transitions API coordinates page and stage navigation, with CSS fallback animations and reduced-motion support. Loading panels animate only during actual requests. References supplied by the user informed the visual direction, but the design and source are original.

## Limitations
Local single-user application, not internet-facing multi-tenant SaaS. Names and types are heuristics; semantic understanding/domain correctness requires review. Column identity, correlation, outlier and leakage flags are not definitive. Business mode prioritizes readable fields; ML uses supervised target scoring, not model training. A preprocessing recipe is not a trained model. Do not interpret a missing-value or completeness metric as a guarantee of data correctness. Text features use length or bounded one-hot categories rather than language embeddings. No target labels, raw rows or arbitrary remote code execution are sent to Gemini.


## Guided interface

Explore & Understand separates overview, data quality, charts and insights into four guided stages. Prepare & Transform uses five stages: configure, review fields, check results, download and insights. Progress bars represent the current stage; indeterminate loading bars are displayed while actual requests run. Local findings use short, plain-language evidence and practical next steps. Data processing, request contracts and original-file preservation remain unchanged.
