<p align="center">
  <img src="docs/images/campusloop-cover.webp" alt="CampusLoop. Share. Find. Learn. A Bennett University campus resource hub." width="100%">
</p>

# CampusLoop

**A campus resource hub for borrowing equipment, recovering lost belongings, and finding study material.** Built as a working prototype for the Mega AI Builderthon at Bennett University.

Equipment requests, lost-property posts, and past papers often live in separate class and hostel chats. CampusLoop gives students one searchable place to find them and a way to follow each request or claim through to completion.

## Builderthon evaluation rubric · 40 points

Projects will receive LLM-based scores against this rubric.

| Criterion | Points | Evaluation question | CampusLoop evidence |
| --- | ---: | --- | --- |
| **Usefulness** | 10 | Does it address a clear campus problem? | Equipment requests, lost-property reports, and past papers are scattered across campus chats. CampusLoop makes them searchable in one place. |
| **Functionality** | 10 | Does the main feature work in the demonstration? | Follow the [prototype walkthrough](#try-the-prototype) to submit a borrow request, review a lost-item match, and trace a study question to its source. |
| **Usability** | 10 | Can a student understand and use it easily? | The [product screenshots](#product-walkthrough) show the student-facing search, borrow form, match suggestions, and study assistant. |
| **Originality & execution** | 10 | Is the solution thoughtful and well put together? | Explore [the implementation](#how-it-works) for ranked lost-and-found matches with reasons, private ownership checks, and page-level citations for study questions. |

## Try the prototype

| Workflow | What to try |
| --- | --- |
| **Discover and borrow** | Search for `servo motor` to see related campus equipment and a source-linked knowledge card. Open a listing and submit a borrow request. Switch to the lender to see the approval and return workflow. |
| **Recover lost belongings** | Report a lost bottle with its colour, brand, and last-seen location. Open **Matches** to see ranked pairs of lost and found reports with the reasons behind each suggestion. Claims support a private ownership check and a campus handover location. |
| **Find study material** | Open the academic library, filter for **Operating Systems**, and select a past paper. Open the study assistant to see a revision checklist linked to extracted questions and their source pages. |

### Product walkthrough

<table>
  <tr>
    <td width="50%"><img src="docs/images/campus-search.webp" alt="Cross-campus search results for servo motor"><br><strong>Campus search</strong><br>Find shared equipment and related campus results.</td>
    <td width="50%"><img src="docs/images/borrow-request.webp" alt="USB-C hub borrow request form with a loan period"><br><strong>Borrowing</strong><br>Request an item and track the loan through return.</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/lost-found-matches.webp" alt="Lost-and-found match suggestions for a bottle"><br><strong>Lost and found</strong><br>Review suggested matches before verifying a claim.</td>
    <td width="50%"><img src="docs/images/study-assistant.webp" alt="Operating Systems revision checklist with source citations"><br><strong>Study assistant</strong><br>Trace revision topics back to uploaded papers.</td>
  </tr>
</table>

## Run locally

### Docker Compose

Requires Docker with the Compose plugin. From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

Open [CampusLoop](http://localhost:3000). Select **Sign in**, then choose a fictional student from the demo list. **Avni Nair** opens the moderator view. The API applies migrations and seeds the demo on startup. Its [interactive documentation](http://localhost:8000/docs) is available once startup completes.

<details>
<summary>Run with SQLite instead of Docker</summary>

Use Python 3.11 and Node.js 22. Optional model dependencies and API keys are unnecessary for this walkthrough.

In the first terminal, from the repository root:

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./campusloop.db
export DEMO_MODE=true
python -m app.migrate
python -m app.seed
uvicorn app.main:app --port 8000
```

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open [CampusLoop](http://localhost:3000). SQLite supports the core demo flows. Use the Compose setup to exercise PostgreSQL and pgvector.

</details>

## How it works

```mermaid
flowchart TD
    A["Next.js web app"] --> B["FastAPI"]
    B --> C["PostgreSQL + pgvector / demo SQLite"]
    B --> D["Private PDF and image storage"]
    B --> E["Local ranking and PDF question retrieval"]
    E --> C
    E --> D
```

- **Campus discovery** normalizes synonyms and handles typos while searching listings, reports, requests, resources, and extracted questions. Search alerts notify students when matching inventory appears.
- **Lost-and-found ranking** uses text, location, date, and item attributes to surface candidates. An optional CLIP model adds image similarity, and the finder or moderator verifies ownership.
- **Academic retrieval** uses PyMuPDF for page-level extraction and combines BM25 with TF-IDF or optional sentence embeddings. The study assistant cites the retrieved questions and pages. Optional PaddleOCR supports scanned PDFs.

The demo includes fictional accounts, listings, and question papers. Local discovery runs without a hosted model and keeps search queries inside CampusLoop. For a campus deployment, the project supports Supabase Auth and private Storage with demo sign-in disabled. See the [architecture](docs/ARCHITECTURE.md) and [API guide](docs/API.md) for configuration and deployment requirements.

## Verify the build

The backend workflow runs the API integration suite for pushes to `main`, pull
requests, and manual dispatch. It uses a temporary SQLite database, disables
optional embedding models, and does not require production secrets or services.

| Check | Command |
| --- | --- |
| API integration tests | `cd backend && python -m pytest -q` |
| Retrieval benchmark | `cd backend && python -m app.evaluate` after seeding |
| Frontend production build | `cd frontend && npm ci && npm run build` |

The [benchmark notes](docs/EVALUATION.md) cover 10 lost-and-found queries and 45 academic topic queries. The labels come from synthetic demo data and measure retrieval against the seeded examples.

| Directory | Contents |
| --- | --- |
| [`frontend/`](frontend/) | Next.js interface, campus workflows, and demo images |
| [`backend/`](backend/) | FastAPI routes, database models, ranking, seeds, and integration tests |
| [`docs/`](docs/) | Architecture, API reference, evaluation, and screenshots |
