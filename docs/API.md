# API guide

FastAPI serves interactive OpenAPI documentation at `/docs` and machine-readable OpenAPI at `/openapi.json`.

## Authentication

Production requests send `Authorization: Bearer <Supabase access token>`. The JWT's signature, issuer, university email domain, and audience are verified by the API. In explicit demo mode only, `X-Demo-User: 1` selects a fictional profile. `GET /auth/config` exposes nonsecret auth settings; `GET /auth/demo-users` is disabled outside demo mode.

## Main endpoints

| Area | Routes | Access |
| --- | --- | --- |
| Students | `GET/PATCH /users/me`, `GET /users/me/contributions`, `GET /users/{id}` | Self for edits and history |
| Dashboard | `GET /stats`, `GET /dashboard`, `GET /activity` | Public stats/feed; signed in dashboard |
| Borrowing | `GET/POST /items`, `GET/PATCH/DELETE /items/{id}`, `POST /items/{id}/request`, `GET/POST /item-requests`, `GET /borrow`, `POST /borrow/{request_id}/{action}`, `POST /borrow/{request_id}/review` | Signed in for writes, actor checked |
| Photos | `POST /items/{id}/images`, `GET /items/{id}/images/{image_id}`, `POST/GET /lost-found/{id}/image` | Signed in; uploader owns writes |
| Lost and found | `GET/POST /lost`, `GET/POST /found`, `GET /locations`, `GET /lost-found/my-reports`, `GET /matches`, `GET/POST /claims`, `POST /claims/{id}/{action}` | Signed in for reports and claims |
| Academics | `GET /resources`, `POST /resources/upload`, `GET /resources/{id}`, `GET /resources/{id}/file`, `GET /resources/search`, `GET /resources/analytics`, `GET /study-assistant` | Signed in for upload, file, assistant |
| Search | `GET /search?q=...`, `GET/POST /search/subscriptions`, `DELETE /search/subscriptions/{id}` | Public search; signed in alerts |
| Community | `GET/POST /messages`, `GET/POST /notifications`, `GET/POST /bookmarks`, `GET /leaderboard`, `POST /reports` | Signed in except leaderboard |
| Moderation | `GET /admin`, `POST /admin/locations`, `PATCH /admin/locations/{id}`, `POST /admin/resources/{id}/verify`, `POST /admin/reports/{id}/resolve`, `POST /admin/reminders/run` | Administrator only |

List endpoints support `offset` and `limit` where appropriate. Offsets must be non-negative and limits must be between 1 and 100; item, report and resource browsing also accept filtering query parameters. Invalid state transitions return `409`, ownership failures return `403`, missing rows return `404`, and invalid uploads return `413` or `415`. File storage keys are never accepted directly from browser requests.

`GET /resources` accepts `q`, `subject`, `semester`, `exam_type`, `degree`, `course_code`, and `academic_year`. Search returns ranked `items`, `related_items`, `reports`, `resources`, `requests`, `questions`, and `related_terms`. Campus inventory is limited to available listings. Search alerts notify a subscriber when a newly listed item matches their query.

Found reports may contain a public `verification_question`; private ownership details remain visible only to their report owner or a moderator. A claimant submits an answer with `POST /claims/{found_id}`. The finder calls `verify` or `reject`, then `handover` with a JSON body such as `{"location":"Library"}`. The claimant calls `confirm` after collection. `GET /claims` includes the handover location, timestamps, and event history. The older finder `return` action remains available for compatibility.

## External knowledge and privacy

The current search endpoint does not forward a student's query to outside services. The servo motor knowledge card contains curated links to [Arduino documentation](https://docs.arduino.cc/learn/electronics/servo-motors) and [TowerPro specifications](https://towerpro.com.tw/product/sg90-7/); links to Wikipedia, GitHub, and Open Library open their home pages without embedding the CampusLoop query. External API credentials are therefore not required for this release. Live external search, its caching and failure handling, require a separate privacy-approved integration that specifies the provider and exact query payload. No external results or citations are fabricated when a provider is unavailable.

## Example demo calls

```bash
curl http://localhost:8000/health
curl http://localhost:8000/items?category=Books
curl -H 'X-Demo-User: 1' http://localhost:8000/dashboard
curl -H 'X-Demo-User: 1' -H 'Content-Type: application/json' \
  -d '{"title":"Need a calculator tomorrow","message":"For an exam"}' \
  http://localhost:8000/item-requests
```
