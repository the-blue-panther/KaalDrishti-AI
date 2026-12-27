# KaalDrishti AI

**KaalDrishti AI** is a Vedic astrology research application built around a Python chart-calculation engine, a FastAPI backend, a browser-based interface, domain-aware interpretation context, and optional LLM / graph-retrieval integrations.

The application separates chart computation from interpretation:

1. The chart engine calculates astronomical positions, chart structures, timing systems, and derived features.
2. The feature and intelligence layers turn chart state into structured inputs and heuristic domain scores.
3. The retrieval layer selects domain-relevant context from Neo4j or an optional JSON graph export.
4. The inference layer combines the chart, retrieved context, and the user's question to produce a conversational response.

> **Project maturity:** This is an actively developed research/prototype application, not a fully production-hardened astrology service. Several chart subsystems are approximate, school-dependent, or not independently reference-validated. Software determinism and agreement with selected reference implementations do not establish astrological or real-world predictive validity.

## Contents

- [Current repository status](#current-repository-status)
- [Features](#features)
- [Architecture](#architecture)
- [Repository structure](#repository-structure)
- [Chart engine](#chart-engine)
- [Feature extraction and intelligence](#feature-extraction-and-intelligence)
- [Knowledge retrieval and graph data](#knowledge-retrieval-and-graph-data)
- [Conversational inference](#conversational-inference)
- [Frontend](#frontend)
- [API reference](#api-reference)
- [Data storage](#data-storage)
- [Installation and local run](#installation-and-local-run)
- [Configuration](#configuration)
- [Tests and CI](#tests-and-ci)
- [Verification status and limitations](#verification-status-and-limitations)
- [Deployment readiness](#deployment-readiness)
- [Security notes](#security-notes)
- [Audit documents](#audit-documents)

---

## Current repository status

This section describes what is present in the tracked GitHub repository on the `main` branch, not every experiment or data file that may exist in a developer's local workspace.

| Area | Current state |
|---|---|
| Browser application | Implemented with static HTML, CSS, and JavaScript served by FastAPI |
| Backend | FastAPI application in `main.py` |
| Authentication | Username/password signup and JWT bearer-token login |
| User/profile persistence | SQLite metadata plus JSON files on the local filesystem |
| Chart calculation | Implemented in `chart_engine/`, with a focused regression suite |
| Feature extraction | Structured positional, strength, relational, temporal, and composite features |
| Domain scoring | Deterministic, weighted astrological heuristics |
| Domain routing | User-selected allowlisted domains, with keyword routing as fallback |
| Neo4j retrieval | Optional; requires a separately hosted and populated Neo4j database |
| JSON graph fallback | Optional; reads a separately supplied Neo4j-style JSON/JSONL export |
| Bundled knowledge graph | **No complete graph export or complete external knowledge corpus is included in the tracked repository** |
| Conversational inference | Current runtime path calls an OpenAI-compatible local bridge at `http://localhost:8001/v1/chat/completions` |
| Gemini / Ollama | Code paths exist, but the current inference selector is hard-coded to bridge mode; these providers are not selectable through `.env.example` alone |
| Prediction calibration | The main API currently reports `calibration_unavailable`; it does not serve validated personal-event probabilities |
| Automated tests | One tracked chart-engine regression test module with 17 test functions |
| Deployment configuration | No Dockerfile or Render Blueprint (`render.yaml`) is currently tracked |
| Production persistence | Not implemented; current SQLite and profile JSON storage are local-filesystem based |

The code audit for this README used `main` commit `e5acfdd5a51f72271884fa64f17bca198ced7392` as its baseline. This README update is documentation-only and does not change chart-engine or runtime behavior.

---

## Features

### Chart calculation

- Geocentric sidereal planetary calculations using PySwissEph.
- Lahiri / Chitrapaksha ayanamsha configuration.
- Mean lunar node by default, with Ketu exactly opposite Rahu.
- Ascendant and house derivation using the conventions described below.
- D1 Rashi chart and multiple divisional-chart calculations.
- Panchang components: Tithi, Paksha, Nakshatra/Pada, Yoga, Karana, and weekday/Vaar handling.
- Vimshottari Mahadasha, Antardasha, and Pratyantardasha tree.
- Additional Dasha modules with differing levels of approximation and verification.
- Transit snapshots and geometry-oriented event searches.
- Derived systems including Shadbala, Ashtakavarga, Graha Drishti, combustion, planetary war, Jaimini, KP, yogas, Navatara, and special/predictive indicators.

### User application

- Signup and login.
- User-specific birth profiles.
- Saved chart matrix for each profile.
- Multiple chat sessions per profile.
- Session titles and chat-history retrieval.
- Profile-scoped memory records.
- Preferred response-language setting.
- Matplotlib chart visualization returned as a base64 image.

### Interpretation context

- Domain routing for career, education, wealth, marriage, children, foreign travel, property, spirituality, and general questions.
- Selection of relevant houses, planetary placements, and divisional charts from the chosen domain.
- Optional Neo4j retrieval for planet-house effects, Dasha results, and interpretation templates.
- Optional JSON graph fallback for structural relationships.
- On-demand Dasha and transit context tools available to the inference layer.

---

## Architecture

~~~text
                         Browser
                            |
                            v
                FastAPI application (main.py)
                 /         |           \
                /          |            \
               v           v             v
         Static UI     User/API       Chart request
       HTML/CSS/JS   authentication        |
                         |                 v
                         |            AstroEngine
                         |                 |
                         |       +---------+---------+
                         |       |         |         |
                         |       v         v         v
                         |   Astronomy  Coordinates Derivations
                         |       |         |         |
                         |       +---------+---------+
                         |                 |
                         |                 v
                         |            ChartState
                         |                 |
                         |                 v
                         |          FeatureExtractor
                         |                 |
                         |                 v
                         |        Domain scoring / DIS
                         |                 |
                         |                 v
                         +----------> RAGCompiler
                                           |
                              +------------+------------+
                              |                         |
                              v                         v
                           Neo4j                 JSON graph export
                              |                         |
                              +------------+------------+
                                           |
                                           v
                                    AstroAgentCore
                                           |
                                           v
                              OpenAI-compatible LLM bridge
                              currently localhost:8001
                                           |
                                           v
                                  Conversational answer
~~~

| Layer | Main location | Responsibility |
|---|---|---|
| Web/API | `main.py` | FastAPI routes, authentication, orchestration, file serving, persistence |
| Frontend | `frontend/` | Browser UI, API calls, profile/session interactions |
| Astronomy and chart engine | `chart_engine/` | Time conversion, ephemeris calls, coordinates, houses, vargas, dashas, transits, derived systems |
| Feature extraction | `feature_extraction/` | Typed structured feature projection from `ChartState` |
| Intelligence/scoring | `intelligence_layer/` | Weighted domain scores and divisional-chart checks |
| Retrieval | `rag_bridge/` | Domain selection and Neo4j / JSON graph context retrieval |
| LLM inference | `agent_inference/` | Prompt construction, bridge calls, context-tool calls, memory extraction |
| Reliability disclosure | `ml/reliability.py` | Adds reliability/calibration limitations and references to responses |

## Repository structure

~~~text
KaalDrishti-AI/
|
+-- main.py
+-- requirements.txt
+-- requirements-dev.txt
+-- .env.example
+-- astro_engine_manifest.json
+-- STARTUP_GUIDE.md
+-- START_ASTRO_AGENT.bat
+-- START_ASTRO_AGENT.ps1
|
+-- chart_engine/
|   +-- engine.py
|   +-- astronomy_core.py
|   +-- core_config.py
|   +-- time_converter.py
|   +-- coordinate_transformer.py
|   +-- astrological_derivation.py
|   +-- chart_state.py
|   +-- models.py
|   +-- angle_utils.py
|   +-- constants.py
|   +-- vimshottari_dasha.py
|   +-- ashtottari_dasha.py
|   +-- yogini_dasha.py
|   +-- kalachakra_dasha.py
|   +-- jaimini_chara_dasha.py
|   +-- additional_dashas.py
|   +-- transits.py
|   +-- navatara.py
|   +-- ashtakavarga.py
|   +-- shadbala.py
|   +-- graha_drishti.py
|   +-- combustion.py
|   +-- jaimini_system.py
|   +-- kp_system.py
|   +-- yoga_detector.py
|   +-- special_features.py
|   +-- predictive_tech.py
|   +-- chart_drawer.py
|
+-- feature_extraction/
|   +-- extractor.py
|   +-- dictionaries.py
|
+-- intelligence_layer/
|   +-- ase.py
|   +-- dis.py
|   +-- ml_calibration.py
|
+-- rag_bridge/
|   +-- graph_query_builder.py
|
+-- agent_inference/
|   +-- core.py
|   +-- context_tools.py
|
+-- frontend/
|   +-- index.html
|   +-- app_v2.js
|   +-- style_v2.css
|   +-- favicon.png
|
+-- ml/
|   +-- reliability.py
|
+-- scripts/
|   +-- check_connectivity.py
|   +-- init_auth_db.py
|
+-- tests/
|   +-- test_chart_engine_regressions.py
|
+-- docs/
|   +-- astro_engine_audit.md
|   +-- chart_engine_audit.md
|   +-- chart_engine_historical_readiness.md
|   +-- dasha_gochar_engine_plan.md
|
+-- .github/workflows/
    +-- chart-engine-regressions.yml
~~~

**Repository-inventory note:** `.gitignore` deliberately excludes local user data, SQLite files, Neo4j exports, private knowledge-graph folders, generated rules, archives, and most of the local `ml/` research workspace. The only currently tracked file under `ml/` is `ml/reliability.py`. Some audit notes describe research-workspace paths that are not present in the current public/tracked tree; those references should not be mistaken for modules or datasets that ship with this checkout.

---

## Chart engine

### Calculation flow

The main public entry point is `AstroEngine.generate_chart(...)` in `chart_engine/engine.py`.

Inputs include:

- Local birth date/time string, normally `YYYY-MM-DD HH:MM:SS`.
- IANA timezone name, for example `Asia/Kolkata`.
- Latitude and longitude in decimal degrees.
- Optional timezone-aware `reference_time_utc` for replayable time-dependent calculations.
- Optional authoritative UT Julian Day override for research/replay inputs.
- Optional node-model selection.

The engine validates inputs, converts the birth instant to UT Julian Day, calculates raw planetary states, transforms coordinates, derives houses and vargas, calculates Panchang and Dasha timelines, calculates transit/derived outputs, and assembles an immutable `ChartState`.

### Declared calculation conventions

| Topic | Current implementation convention |
|---|---|
| Zodiac | Geocentric sidereal |
| Ayanamsha | Lahiri / Chitrapaksha |
| Lunar node | Mean node by default; Ketu opposite Rahu |
| Ascendant | Derived using Placidus cusps, then shifted into the sidereal frame |
| Planet house mapping | Whole Sign houses from the natal Ascendant |
| Vimshottari year | Fixed 365.2425-day year |
| Dasha interval ownership | Exact UTC, half-open intervals `[start, end)` |
| Transit time | A reference instant can be supplied for replay; otherwise runtime time is used |
| Chart payload schema | ChartState schema 1.4, as recorded by the engine audit |

The ephemeris source must not be assumed from the requested flag alone. PySwissEph can fall back to Moshier calculations when Swiss Ephemeris data files are unavailable. The engine records effective source/flags in chart metadata; the audited environment reported Moshier for ordinary planets and a Swiss Ephemeris mean-node calculation. Check the metadata of an actual result before making precision claims.

### Chart engine module guide

| Module | Responsibility |
|---|---|
| `engine.py` | Orchestrates chart generation and assembles `ChartState` |
| `astronomy_core.py` | Raw planetary states from Swiss Ephemeris |
| `core_config.py` | Process-level Swiss Ephemeris configuration and synchronized sidereal-mode handling |
| `time_converter.py` | Local timezone, UTC, and Julian Day conversions |
| `coordinate_transformer.py` | Converts raw astronomical states into astrological positions |
| `astrological_derivation.py` | Houses, vargas, Panchang, and derived chart calculations |
| `chart_state.py` / `models.py` | Pydantic state models, validation, and immutable chart representation |
| `angle_utils.py` / `constants.py` | Shared angular arithmetic and calculation constants |
| `vimshottari_dasha.py` | Vimshottari MD/AD/PD timeline tree and period lookup |
| `ashtottari_dasha.py` | Ashtottari Dasha implementation |
| `yogini_dasha.py` | Yogini Dasha implementation |
| `kalachakra_dasha.py` | Kalachakra Dasha implementation |
| `jaimini_chara_dasha.py` | Jaimini Chara Dasha |
| `additional_dashas.py` | Additional Dasha variants and Dasha Sandhi analysis |
| `transits.py` | Transit snapshots, sign/house ingresses, stations, and configured exact contacts |
| `navatara.py` | Navatara Chakra calculations |
| `shadbala.py` | Six-fold planetary strength calculations |
| `ashtakavarga.py` | Bhinna/Sarvashtakavarga and current Shodhana helpers |
| `graha_drishti.py` | Planetary aspect destinations and aspect-strength calculations |
| `combustion.py` | Combustion and planetary-war calculations |
| `jaimini_system.py` | Jaimini karaka, Arudha, and related calculations |
| `kp_system.py` | KP sub-lord, significator, and ruling-planet calculations |
| `yoga_detector.py` | Rule-based yoga detection |
| `special_features.py` | Special chart indicators and auxiliary calculations |
| `predictive_tech.py` | Heuristic predictive/auxiliary indicators and suggestions |
| `chart_drawer.py` | Matplotlib-based chart-image generation |

### Dasha and transit details

The engine contains a full nested Vimshottari structure with Mahadasha, Antardasha, and Pratyantardasha periods. Exact timestamps are retained for boundary-sensitive lookup. The configured 365.2425-day year is a deliberate convention; absolute dates should not be compared with calendar-year implementations without normalizing the convention first.

Other Dasha modules are present, but their presence does not mean each has complete classical or independent reference validation. Ashtottari's current mapping is documented as approximate relative to the classical 28-star/Abhijit treatment. Yogini, Kalachakra, Jaimini, and the additional systems remain at different levels of verification.

The transit layer includes replayable snapshots, sidereal sign-ingress search (including direct/retrograde re-entry), natal Whole-Sign house ingress mapping, longitude-speed station detection, and caller-configured exact ecliptic-longitude contacts.

These are geometric calculations. The current project plan still lists a complete Dasha-at-transit-event overlay/query as not implemented. Transit geometry does not validate traditional transit-effect interpretations.

---

## Feature extraction and intelligence

### Feature extraction

`FeatureExtractor` in `feature_extraction/extractor.py` projects the canonical `ChartState` into a typed `FeatureSet`.

Feature groups include positional, strength, relational, temporal, and composite features. `feature_extraction/dictionaries.py` contains static rule dictionaries and helpers for sign lordship, exaltation, debilitation, Moolatrikona, own signs, natural friendships/enmities, temporary relationships, compound relationships, and Dasha-lord order.

### Domain scoring

`AstrologicalScoringEngine` in `intelligence_layer/ase.py` contains weighted scoring functions for career, marriage/relationships, wealth, health, education, children, spirituality, foreign travel, property, and vehicles/luxuries.

These scores are deterministic, rule-based heuristics. They are not trained or calibrated probabilities, and a HIGH/MEDIUM/LOW band is not an empirically established likelihood of a life event.

`DivisionalIntelligenceSystem` in `intelligence_layer/dis.py` currently includes a D10 career-validation heuristic. Its output is a project-specific rule signal, not an independently validated predictive model.

`intelligence_layer/ml_calibration.py` contains an ML-calibration class, but the live API's `build_prediction_calibration(...)` currently returns `calibration_unavailable` with no candidate windows. The application must not be described as currently producing validated ML-based event probabilities.

---

## Knowledge retrieval and graph data

### Domain routing

`rag_bridge/graph_query_builder.py` defines the supported domains: `career`, `education`, `wealth`, `marriage`, `children`, `foreign_travel`, `property`, `spiritual`, and `general`.

The chat API accepts optional selected-domain tags. Validated user-selected tags take priority. Keyword routing is retained as a fallback for internal/direct callers and includes English and Bengali keyword hints.

For a selected domain, the retrieval layer determines relevant houses, chart types, domain terms, and related house lords from extracted chart features.

### Neo4j retrieval

Neo4j is optional and is not required to calculate the astronomical chart.

When all three connection settings are supplied, `RAGCompiler` attempts parameterized Neo4j queries for:

- Planet-to-house effects using `GIVES_IN_HOUSE`.
- Dasha-to-life-theme results using `GIVES_RESULT`.
- Interpretation templates using the `InterpretationTemplate` label.

The graph must contain compatible node labels/properties and relationship types. A Neo4j instance without the expected imported dataset will not automatically provide meaningful astrology knowledge.

### JSON graph fallback

If Neo4j is unavailable, the RAG layer can load an external export specified by `NEO4J_JSON_BACKUP_PATH`.

The loader supports an exported wrapper containing a `data` JSONL string, a dictionary containing `data`, and legacy JSONL input. The fallback derives structural associations from:

- `House -[REPRESENTS]-> LifeTheme`
- `Planet -[SIGNIFIES]-> LifeTheme`
- `Mahadasha -[ACTIVATES]-> LifeTheme`

**Important limitation:** the current fallback code explicitly documents that the export does not contain the online `GIVES_IN_HOUSE` / `GIVES_RESULT` personalized effect paragraphs. It returns structural associations and explanatory notes, not a semantically equivalent replacement for every Neo4j retrieval result.

### What is and is not bundled

The tracked repository contains the retrieval code, domain maps, and a path-based JSON fallback loader. It does **not** currently contain the complete Neo4j database export or the private knowledge-graph folders excluded by `.gitignore`. Setting `NEO4J_JSON_BACKUP_PATH` to an empty/nonexistent path does not create a knowledge base; the file must be supplied separately.

For a small or mostly static knowledge base, structured JSON/JSONL plus Python indexes may be sufficient. A graph database becomes useful when the application needs frequent multi-hop traversal, dynamic relationship updates, graph algorithms, or large interconnected queries. The current code supports a Neo4j query path and a narrower JSON structural fallback; it does not yet provide a complete interchangeable JSON knowledge-base implementation.

---

## Conversational inference

`AstroAgentCore` in `agent_inference/core.py` builds prompts from the user's question and preferred language, canonical chart and extracted features, scoring output, retrieved graph context, recent chat history, profile memory, and optional Dasha/transit tool results.

`agent_inference/context_tools.py` implements on-demand context tools for Dasha and transit queries. The inference core can parse tool-call requests from the model response, run supported tools against the current `ChartState`, and send their results back for a final answer.

### Current LLM runtime constraint

The current `generate_response(...)` implementation sets `llm_mode = "bridge"` directly. The active bridge methods call:

~~~text
http://localhost:8001/v1/chat/completions
~~~

The expected bridge exposes an OpenAI-compatible Chat Completions endpoint. It is not started by FastAPI itself and no bridge server is included in the tracked repository.

The source also contains Gemini API and Ollama execution branches, but the current hard-coded mode selector does not select those branches. `GEMINI_API_KEY` and `OLLAMA_MODEL` in `.env.example` do not, by themselves, activate those providers.

**Deployment consequence:** when KaalDrishti is hosted on Render or another remote platform, `localhost` refers to the application container itself. Chat will not work there unless a compatible bridge is also running in the same network namespace, or the inference code is changed to use a configurable remote LLM endpoint/provider. Chart calculation and agent chat have different runtime dependencies.

---

## Frontend

The frontend is a static browser application; it does not currently use a Node/Vite build pipeline.

| File | Responsibility |
|---|---|
| `frontend/index.html` | Dashboard markup, profile modal, authentication modal, analysis sections |
| `frontend/style_v2.css` | Styling and layout |
| `frontend/app_v2.js` | Browser state, form handling, API calls, charts, and chat UI |
| `frontend/favicon.png` | Favicon |

FastAPI mounts the `frontend/` directory at `/static` and serves `frontend/index.html` at `/`.

The UI includes authentication, profile creation/selection, chat sessions, language preference, chart details, Varga charts, Dasha timeline, advanced analysis cards, Navatara display, and chart-image rendering.

---

## API reference

Interactive OpenAPI documentation is available when the server is running:

- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Health endpoint: `http://127.0.0.1:8000/health`

The route list below reflects the decorators currently present in `main.py`.

### Health and frontend

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Serve the browser application |
| `GET` | `/health` | Basic service health response |
| `GET` | `/favicon.ico` | Serve favicon |
| `GET` | `/static/...` | Serve frontend assets |

### Authentication and settings

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/signup` | Create a user account |
| `POST` | `/api/token` | Obtain a JWT bearer token using OAuth2 form fields |
| `GET` | `/api/me` | Return the authenticated user |
| `GET` | `/api/settings` | Read user settings |
| `POST` | `/api/settings` | Update settings, including preferred language |

### Profiles, sessions, memory, and chat

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/existing_profiles` | Search/list existing profiles for the signed-in user |
| `GET` | `/api/profiles` | List profile summaries |
| `DELETE` | `/api/profiles/{profile_name}` | Delete a profile |
| `GET` | `/api/sessions` | List sessions, optionally filtered by profile |
| `POST` | `/api/sessions` | Create a chat session |
| `PUT` | `/api/sessions/{session_id}` | Update session title |
| `DELETE` | `/api/sessions/{session_id}` | Delete a session |
| `POST` | `/api/sessions/{session_id}/generate_title` | Generate a session title |
| `GET` | `/api/sessions/{session_id}/history` | Read a session transcript |
| `GET` | `/api/profile_memory` | Read profile memory |
| `POST` | `/api/profile_memory` | Add a memory item |
| `PUT` | `/api/profile_memory/{memory_id}` | Update a memory item |
| `DELETE` | `/api/profile_memory/{memory_id}` | Delete a memory item |
| `GET` | `/api/chat_history` | Read legacy/profile-level chat history |
| `POST` | `/agent_chat` | Run the chart-aware conversational flow |

### Chart endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/chart_matrix` | Read a saved chart matrix; may regenerate an obsolete/incomplete cache from birth details |
| `POST` | `/generate_chart_data` | Generate a chart payload and structured feature/intelligence results |
| `POST` | `/generate_chart_image` | Generate a chart image and return its base64 representation |

The chart-generation request uses these fields:

~~~json
{
  "local_time": "YYYY-MM-DD HH:MM:SS",
  "timezone": "Asia/Kolkata",
  "latitude": 22.5726,
  "longitude": 88.3639,
  "location_name": "Kolkata",
  "gender": "Male"
}
~~~

The chat request contains a seeker name, birth data, question, optional session ID, and optional selected-domain tags.

**Authentication note:** profile, session, memory, chart-matrix, chart-data, and chat routes use the authenticated-user dependency where declared in `main.py`. The chart-image route currently has no user dependency in its decorator. Review route-level exposure and authorization before making the service public.

### Chart payload

The API's chart-matrix projection currently includes metadata, planetary positions, divisional charts, Dasha timeline, Panchang, current transits, Shadbala and its summary, Ashtakavarga, Graha Drishti, combustion, Jaimini, KP, Vargottama, special features, predictive-tech fields, Navatara, semantic features, quantitative intelligence, prediction calibration, and the deprecated `empirical_predictions` compatibility alias.

The API currently sets `prediction_calibration.status` to `calibration_unavailable`; the legacy `empirical_predictions` field must not be read as a validated prediction result.

---

## Data storage

The current application uses **SQLite plus local JSON files**. It does not currently use PostgreSQL or a cloud object store.

### SQLite database

At startup, `main.py` opens `users.db` in the project working directory and ensures these tables exist:

| Table | Purpose |
|---|---|
| `users` | Username, password hash, preferred language |
| `chat_sessions` | Session metadata, ownership, profile, title, timestamps, active flag |
| `profile_memory` | Profile-scoped key/value memory records and source/timestamps |

Passwords are hashed with Passlib's PBKDF2-SHA256 scheme. Authentication tokens are JWTs.

### User/profile files

User-specific files are written under the local `users/` directory. The current layout is approximately:

~~~text
users/
+-- <username>/
    +-- profiles/
        +-- <profile_name>/
            |-- birth_details.json
            |-- chart_matrix.json
            |-- chat_history.json
            +-- sessions/
                +-- session_<session_id>.json
~~~

- `birth_details.json` stores profile birth metadata.
- `chart_matrix.json` stores a derived chart/cache payload. The code treats it as a derived artifact, not the canonical source of chart computation; obsolete or incomplete matrices may be regenerated from birth details.
- `chat_history.json` stores legacy/profile-level chat history.
- `sessions/session_<id>.json` stores per-session transcript content.
- Session metadata and profile memory records are stored in SQLite.

### Persistence warning

This storage design is suitable for local development and single-instance experimentation. It is **not safe as-is for an ephemeral hosting filesystem**. A restart, rebuild, redeploy, or host migration can lose SQLite and JSON data unless the host provides a correctly configured persistent disk and backups.

For a multi-instance or production deployment, move account/session/memory metadata to a managed database, move profile documents and transcripts to durable storage (or store them in the database), add migrations/backups, and ensure concurrent requests do not share an unsafe process-global SQLite connection.

The `.gitignore` excludes `/users/`, `*.db`, `*.sqlite`, and `*.sqlite3`. User data and local databases must never be committed to the public repository.

---

## Installation and local run

### Requirements

- Python 3.11 is the recommended/tested runtime line.
- Git.
- A supported operating system with the dependencies available.
- Internet access during installation to obtain Python packages.
- Optional external services only if using their corresponding features.

### 1. Clone the repository

~~~bash
git clone https://github.com/the-blue-panther/KaalDrishti-AI.git
cd KaalDrishti-AI
~~~

### 2. Create a virtual environment

~~~bash
python -m venv .venv
~~~

Activate it:

**Windows PowerShell**

~~~powershell
.\.venv\Scripts\Activate.ps1
~~~

**Windows Command Prompt**

~~~bat
.venv\Scripts\activate.bat
~~~

**macOS / Linux**

~~~bash
source .venv/bin/activate
~~~

### 3. Install dependencies

For application runtime:

~~~bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

For development and tests:

~~~bash
python -m pip install -r requirements-dev.txt
~~~

`requirements-dev.txt` includes runtime requirements and pytest. The current requirements file pins the TimezoneFinder data packages but does not fully lock every dependency to an exact version. For repeatable deployments, generate and maintain a tested lock file or constraints file.

### 4. Create local environment configuration

~~~bash
cp .env.example .env
~~~

On Windows PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Set a long, unique `ASTRO_AGENT_SECRET_KEY` before using authentication. Configure Neo4j or inference settings only when those services are available.

### 5. Start FastAPI

~~~bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
~~~

Open `http://127.0.0.1:8000`. Useful development endpoints are `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/health`.

The Windows launcher scripts are also included. They expect a virtual environment directory named `venv`; when using `.venv`, activate it and run the Uvicorn command above directly.

---

## Configuration

Copy `.env.example` to `.env`. The actual `.env` file is ignored by Git.

| Variable | Required? | Purpose / current behavior |
|---|---|---|
| `ASTRO_AGENT_SECRET_KEY` | Required for stable authentication | JWT signing secret. If absent, the code generates a random process-start secret; tokens can become invalid after a restart. Set a stable secret for persistent use. |
| `GEMINI_API_KEY` | Optional for the Gemini code path | Gemini API credential. The current runtime selector is hard-coded to bridge mode, so this variable alone does not activate Gemini. |
| `NEO4J_URI` | Optional | Neo4j connection URI |
| `NEO4J_USERNAME` | Optional | Neo4j username |
| `NEO4J_PASSWORD` | Optional | Neo4j password |
| `NEO4J_JSON_BACKUP_PATH` | Optional | Filesystem path to an external Neo4j-style graph export used by the JSON fallback |
| `OLLAMA_MODEL` | Optional | Model name used by the Ollama code path; current hard-coded bridge mode does not select it |

Do not commit secrets, API keys, production user data, graph exports, or private knowledge corpora.

---

## Tests and CI

### Current tracked regression suite

The public repository currently contains `tests/test_chart_engine_regressions.py` with 17 focused test functions covering:

- Angle normalization and circular boundary behavior.
- Validation of raw astronomical state values.
- Nakshatra/Pada boundary handling.
- Navatara cycle ordering.
- KP sub-lord wraparound and boundary handling.
- Jaimini Chara Karaka and Arudha cases.
- Chara Dasha ordering.
- Paksha Bala monotonic behavior.
- Local-sunrise weekday and sunset behavior.
- Recursive Dasha Sandhi traversal.
- Ashtottari balance and cycle coverage.
- Yogini cycle boundaries.
- Full Kolkata chart-generation integration.
- Mahabhagya day/night branches.
- Ashtakavarga checksum and Lagna handling.
- Kalachakra Pada indexing.
- Import checks across all 26 chart-engine modules.

Run the focused suite:

~~~bash
python -m pytest -q tests/test_chart_engine_regressions.py
~~~

Run a syntax compilation check:

~~~bash
python -m compileall -q chart_engine feature_extraction intelligence_layer rag_bridge agent_inference main.py
~~~

### GitHub Actions

The workflow is `.github/workflows/chart-engine-regressions.yml`.

- Runner: Ubuntu.
- Python: 3.11.
- Installs the focused chart-test dependencies.
- Runs `python -m pytest -q tests/test_chart_engine_regressions.py`.
- Triggers on selected chart-engine/test/workflow changes in `bugfix/**` pushes and matching pull requests targeting `main`.

The workflow uses path filters. A README-only or unrelated frontend/API change does not currently trigger this chart-engine workflow.

Older audit notes mention a broader 113-test run in a separate project environment. That historical count is **not** the number of test functions currently present in the tracked public repository. Use the current test files and Actions results when reporting reproducible CI coverage.

---

## Verification status and limitations

The project distinguishes mathematical/software checks from verification of astrological interpretations.

### Areas with meaningful implementation and partial reference checks

| Component | Current evidence | Remaining limitation |
|---|---|---|
| Time conversion | UTC/Julian Day round trips and DST ambiguous/nonexistent-time rejection are covered in the historical readiness audit | Historical timezone provenance and broad timezone/date coverage remain incomplete |
| Sidereal positions | Lahiri configuration, mean node, ephemeris-source metadata, and selected JPL Horizons/reference checks | The audited runtime used Moshier for ordinary planets; broad independent ephemeris-family comparisons remain open |
| Ascendant and houses | Selected regional chart comparisons; Placidus Ascendant with Whole-Sign planetary houses | Polar, high-latitude, and broad independent house-reference tests remain open |
| Vargas | Several divisional charts are implemented and selected divisions have cross-engine/reference fixtures | Not every division has independent references; conventions can differ between schools |
| Panchang | Boundary arithmetic, sunrise/Vaar regression, and a selected historical Panchang fixture | External labels and transition times are not comprehensively validated across locations and traditions |
| Vimshottari | Nested MD/AD/PD calculations, exact boundary arithmetic, parent tiling, and selected cross-engine comparisons | Absolute dates differ across year conventions; the 365.2425-day convention must be stated |
| Transit geometry | Replayable snapshots, ingress, station, and selected exact-contact reference checks | Broad body/date coverage remains incomplete; transit-effect interpretation is not validated |
| Combustion / planetary war | Angular-distance, threshold, retrograde, and latitude-related regression cases | Thresholds are tradition-dependent; severity penalties remain heuristic |

### Experimental, approximate, or not production-verified

| Component | Current limitation |
|---|---|
| Shadbala | Several Kala Bala terms use defaults/simplifications; no complete independent numerical golden table. Do not use the current total as a verified classical strength measure. |
| Ashtakavarga | The 337 total is only a checksum. BAV cell-level agreement and Shodhana rules (including zero-bindus and occupancy conditions) remain unresolved. Exclude from reliability scoring. |
| KP | The ayanamsha model is simplified and cusp input is approximate/synthetic unless true cusps are supplied. Not production-verified. |
| Jaimini and other Dasha systems | Implementations exist, but several lack sufficiently broad independent reference fixtures or use convention-dependent approximations. |
| Graha Drishti | Some destinations are deterministic, but strength interpolation and Rahu/Ketu aspect choices are school-dependent/heuristic. |
| Yogas and special features | Rule definitions can vary by authority or tradition. Software output is not proof of a universally accepted classical interpretation. |
| Predictive/medical/remedy indicators | Heuristic indicators only. They are not medical facts, professional advice, or validated real-world forecasts. |
| Uncertainty score | A limited five-minute sensitivity indicator, not a calibrated probability or statistical confidence measure. |
| Empirical prediction/calibration | The live API returns `calibration_unavailable`; no validated personal-event probability is served. |
| Dasha × Gochar event overlay | Listed as not implemented in the current design plan. |

A calculation can be deterministic and still use an approximate formula. Matching another implementation can demonstrate convention/software agreement without proving that the underlying interpretation predicts real-world outcomes.

---

## Deployment readiness

### Current status: local application, not deployment-ready without changes

The repository can run as a single FastAPI process for local development. A basic Render Web Service or similar host can run the Python application, but the current code should not be deployed as a persistent public service without addressing the following:

1. **Persistent user data:** SQLite and JSON profile/session files live on the instance filesystem. Ephemeral filesystems can lose this data on restart/redeploy. The app does not yet provide a managed PostgreSQL adapter or object-storage layer.
2. **LLM bridge:** the active inference path expects `localhost:8001`. A remote host will not automatically have this bridge process.
3. **Secrets:** a stable `ASTRO_AGENT_SECRET_KEY` must be supplied through the host's secret/environment settings.
4. **CORS and authorization review:** current CORS middleware uses wildcard origins with credentials enabled. Production should use an explicit trusted-origin allowlist, and every public route should be reviewed for authentication/authorization.
5. **Database lifecycle:** the current SQLite connection is initialized globally. A multi-worker/multi-instance deployment needs a properly managed database connection/session layer and migrations.
6. **Build/start configuration:** there is no tracked Dockerfile or Render Blueprint. Configure the platform with the correct Python build and Uvicorn start commands.
7. **Resource usage:** PySwissEph, TimezoneFinder, NumPy, scikit-learn, and Matplotlib have memory/storage implications. Verify the selected host's memory and CPU limits with real chart-generation requests.
8. **Backups and monitoring:** user data backups, error logging, rate limits, health checks, and operational monitoring need to be configured before public use.

A safe deployment sequence is to make the LLM endpoint configurable; move user/account/session/memory persistence to a managed database and durable storage; restrict CORS and review authorization; add migrations/backups and a dependency lock; then run end-to-end tests for signup, login, profile creation, chart generation, session storage, chat, and data recovery after redeployment.

Connecting GitHub to a hosting provider is not enough to make user accounts and birth profiles durable.

---

## Security notes

- Never commit `.env`, tokens, passwords, API keys, private Neo4j exports, user profiles, local SQLite databases, or generated research datasets.
- Use a long, stable JWT secret from the host's secret manager.
- Set explicit CORS origins before public deployment.
- Review all API routes for authentication, authorization, input validation, rate limiting, and ownership checks.
- Back up `users.db` and the `users/` directory during local development if the data matters.
- Do not expose profile birth details, chat transcripts, or memory records in logs or public assets.
- Treat external LLM output as untrusted input; tool execution should remain allowlisted and parameterized.
- Neo4j query values are parameterized; do not interpolate user text directly into Cypher.
- Treat astrology interpretations, health-related indicators, and event-timing outputs as exploratory content rather than factual guarantees.

---

## Audit documents

| Document | Purpose |
|---|---|
| [Astro engine audit](docs/astro_engine_audit.md) | Architecture and numerical-engine audit snapshot, including source/provenance and reference-vector status |
| [Chart engine audit](docs/chart_engine_audit.md) | Earlier subsystem readiness audit and known approximations |
| [Chart engine historical readiness](docs/chart_engine_historical_readiness.md) | Follow-up changes, verification evidence, component readiness, and remaining reference work |
| [Dasha + Gochar implementation plan](docs/dasha_gochar_engine_plan.md) | Supported conventions, transit/Dasha scope, phased implementation gates, and outstanding work |
| [Astro engine manifest](astro_engine_manifest.json) | Machine-readable engine/convention and component-verification snapshot |

The audit files are dated snapshots, not automatically regenerated release reports. `astro_engine_manifest.json` records an audit profile created on 2026-10-01 and includes a historical commit identifier; do not assume that identifier is the current `main` HEAD. Some research-pipeline paths described in audit prose are intentionally absent from the tracked repository due to `.gitignore` and separate local research storage. Confirm the current tree and test files before treating a historical note as a shipped-code inventory.

---

## License

No `LICENSE` file is currently present in the tracked repository. Until a license is added, do not assume the code is released under an open-source license or that reuse/redistribution is permitted.
