# CampusLoop architecture

## Service boundaries

```text
Next.js App Router (TypeScript, Tailwind, Shadcn-style primitives)
  ├─ Supabase Auth browser session or explicit fictional demo account
  ├─ FastAPI REST requests
  └─ Supabase Realtime subscription for notifications when configured
                    ↓
FastAPI (Pydantic validation, ownership checks, moderation)
  ├─ SQLAlchemy → PostgreSQL + pgvector (SQLite only for the portable demo)
  ├─ Supabase private Storage or local private upload volume
  ├─ PyMuPDF → optional PaddleOCR → pages, chunks, questions
  └─ BM25 + optional sentence embeddings → reciprocal rank fusion
```

The backend holds the database and Storage service credentials. The browser receives only the Supabase URL and anonymous key. Auth tokens are verified against Supabase's asymmetric signing keys, issuer and audience. The fictional demo user header is accepted only with `DEMO_MODE=true` and must be disabled for a real deployment.

## Data model

`users` contains auth identity and role; `user_profiles` contains public display fields and private hostel information. `items` has one owner and many `item_images`, `item_requests`, and `borrow_transactions`. A transaction belongs to one accepted request and can have verified `borrow_reviews`. The `lost_found` table uses `kind=lost|found`; PostgreSQL exposes separate `lost_items` and `found_items` views. Matches join one report of each kind, and claims require manual finder or moderator verification. Sensitive ownership details are filtered from API responses.

`academic_resources` holds metadata and private storage keys; `document_pages`, `document_chunks`, and `extracted_questions` preserve provenance. `document_embeddings` stores vectors when the optional model is enabled. Notifications, conversations, messages, bookmarks, reports, points, badges, and audit logs complete the shared campus workflow. `campus_locations` supplies configurable report and handover choices; `claim_events` records the handover history; `search_subscriptions` tracks private listing alerts. Foreign keys and unique constraints are in the SQLAlchemy schema. The additive `002_campus_upgrade.sql` migration adds indexes; the portable migration adds new claim and report columns to existing SQLite databases. The PostgreSQL migration adds pgvector, HNSW and text indexes, views and baseline RLS policies. The API's database owner role bypasses RLS and applies server-side authorization checks. A restricted direct database role must set `app.user_id` per transaction and receive only the grants it needs.

## Core workflows

**Borrowing:** available → requested → accepted → borrowed → return requested → returned. PostgreSQL locks the item row when a lender accepts a request, so another acceptance cannot reserve the same item. Competing requests are rejected. Return confirmation records a transaction and awards points. All transitions verify the actor on the server.

**Lost and found:** reports are matched when created. Text, location, date and attributes contribute to a configurable score. When both images and CLIP are available, image similarity contributes 30%; otherwise that weight is redistributed. The score is a ranking signal, not an ownership probability. A claim records a private answer. The finder or administrator verifies it, chooses a public handover location, and the claimant confirms collection. Every transition records an event; completed recoveries award Loop Points.

**Campus search:** the `/search` route classifies intent, normalizes synonyms, tolerates spelling mistakes, and ranks campus items, reports, requests, resources, and questions. Related searches and listing subscriptions provide useful next steps when inventory is empty. The browser does not send a student's CampusLoop query to public search APIs. Curated source links are separate from internal inventory.

**Academic documents:** upload validates PDF signature, size and hash, then stores the file privately. PyMuPDF extracts pages; optional PaddleOCR handles scanned pages. Questions retain page and source document identifiers. Search combines BM25 and TF-IDF or optional Sentence Transformer similarity through reciprocal rank fusion. The study assistant is a source-grounded checklist and question collection; it does not invent future exam predictions.

## Configuration and production notes

- Use `DEMO_MODE=false`, a Supabase project with asymmetric JWT signing, a private Storage bucket, and a PostgreSQL database before real students join.
- Set `FRONTEND_ORIGINS` to exact deployed frontend origins. Use HTTPS end to end.
- A scheduled job can invoke `/admin/reminders/run` using an administrator token. The in-memory rate limit is suitable for one API process; use a shared Redis limiter for multiple replicas.
- Supabase Realtime must publish `notifications` changes and allow each authenticated student to read only their own rows. Polling every 15 seconds is the fallback.
- The optional AI models can be installed from `requirements-ai.txt`; set `ENABLE_EMBEDDINGS` or `ENABLE_IMAGE_EMBEDDINGS` only after model weights are available. CLIP and OCR add substantial startup memory and time.
- Run a malware scanner, content moderation, backup policy, observability, and campus policy review before accepting real uploads. The current project is a hackathon demonstration, not a completed public deployment.
