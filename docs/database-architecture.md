# Neuro Database Architecture

## 1. Purpose

This document describes how to add a persistent data layer to Neuro.

The current application is an inference demo, not a database-backed system:

- `api/main.py` accepts a BraTS `.h5` upload, writes it to a temporary file, runs inference, and returns the result.
- The temporary upload is deleted after the request finishes.
- Sample cases are static `.json` and `.png` files under `frontend/public/demos/`.
- The model checkpoint and training artifacts are files, not database records.
- There is no login, durable scan history, audit trail, review workflow, or stored prediction record.

The proposed data layer should add persistence without turning the inference service into a general-purpose file server or putting medical image bytes into relational tables.

## 2. Recommendation

Use **Neon Postgres** as the system of record, with an object-storage layer for scan files and generated images.

Keep the existing FastAPI service as the inference boundary and add a small application/API layer around it.

Recommended first implementation:

1. Neon Postgres stores users, workspaces, cases, scans, model versions, prediction jobs, prediction results, reviews, and audit events.
2. Object storage stores `.h5`, NIfTI/DICOM-derived files, masks, overlays, and other large artifacts.
3. FastAPI continues to perform model loading and inference.
4. The frontend calls authenticated application endpoints, never the database directly.
5. A prediction is represented as a job and a durable result, even if the first version executes synchronously.
6. Database migrations are committed to the repository and tested on a Neon development branch before production.

Neon is the better fit for this repository because the backend is already Python/FastAPI and the likely data is relational: a case has scans, a scan has prediction jobs, a job uses a model version, and users have roles in workspaces. PostgreSQL also gives us SQL, foreign keys, constraints, transactions, reporting queries, and a migration path to more advanced analytics.

Convex is a reasonable alternative for a new TypeScript-first, highly realtime product. It is not the best default here because it would introduce a second backend programming model beside Python inference, make SQL-based reporting less direct, and require a separate design for durable medical artifacts and integration boundaries.

## 3. What the database is for

The database should be used for durable, queryable application facts. It should not be used as a dump for every byte produced by a model.

### 3.1 Product capabilities beyond patient records

The most valuable uses are operational and scientific, not just patient storage:

| Capability | What is persisted | Why it matters |
| --- | --- | --- |
| Scan intake | Original filename, modality, dimensions, checksum, de-identification state, storage key | Makes uploads traceable and prevents duplicate processing. |
| Prediction history | Model version, parameters, status, latency, confidence/statistics, artifact links | Allows users to reproduce and compare results. |
| Review workflow | Reviewer identity, approval/rejection, corrections, comments, review timestamps | Turns a visual demo into a reviewable clinical/research workflow. |
| Dataset curation | Dataset, cohort, split, inclusion/exclusion reason, label provenance | Supports training, validation, and controlled evaluation sets. |
| Model registry | Checkpoint URI, git commit, training dataset, metrics, status, deployment state | Makes deployed model behavior explainable and reversible. |
| Experiment tracking | Run configuration, hyperparameters, metrics, artifacts, parent model | Enables research comparison without relying on local JSON files. |
| Job operations | Queue state, retries, worker, error messages, started/completed times | Makes failed or slow inference diagnosable. |
| Audit and governance | Who accessed, changed, reviewed, exported, or deleted what | Needed for accountability and future compliance work. |
| Collaboration | Organizations/workspaces, memberships, invitations, comments, assignments | Supports teams without mixing their data. |
| Notifications | In-app notifications and delivery state | Lets users know when a prediction or review is ready. |
| Usage and billing | Inference counts, storage usage, compute duration, plan limits | Enables quotas and cost visibility if the app becomes a service. |
| Analytics | Turnaround time, model performance by cohort, failure rates, review agreement | Helps improve both the product and the model. |

These features can be added incrementally. The minimum useful slice is: `users`, `workspaces`, `cases`, `scans`, `model_versions`, `prediction_jobs`, `prediction_results`, and `audit_events`.

### 3.2 What should not go in Postgres

Do not store the binary scan, mask, or overlay directly in a Postgres `bytea` column for the normal path. Store the object in private object storage and keep only its metadata and immutable storage key in Postgres.

Exceptions can be made for very small thumbnails or derived previews, but they should be an explicit optimization rather than the primary storage strategy.

The database should also not be the source of truth for model weights. Checkpoints belong in a versioned artifact store; the `model_versions` table records which artifact was used.

## 4. Proposed logical schema

The design separates four concerns:

1. **Identity and tenancy:** users, workspaces, and memberships.
2. **Clinical/research objects:** cases, scans, datasets, and labels.
3. **Inference:** model versions, prediction jobs, results, and artifacts.
4. **Governance:** reviews, audit events, and retention/deletion state.

### 4.1 Mermaid entity relationship diagram

```mermaid
erDiagram
    users {
        uuid id PK
        text email UK
        text display_name
        timestamptz created_at
        timestamptz disabled_at
    }

    workspaces {
        uuid id PK
        text name
        text slug UK
        text status
        timestamptz created_at
    }

    workspace_members {
        uuid workspace_id PK, FK
        uuid user_id PK, FK
        text role
        timestamptz joined_at
    }

    cases {
        uuid id PK
        uuid workspace_id FK
        text external_ref
        text pseudonym
        text status
        timestamptz created_at
        timestamptz deleted_at
    }

    scans {
        uuid id PK
        uuid case_id FK
        text modality
        text source_format
        text storage_key UK
        text sha256 UK
        bigint bytes
        jsonb dimensions
        text deidentification_status
        timestamptz uploaded_at
    }

    datasets {
        uuid id PK
        uuid workspace_id FK
        text name
        text version
        text split
        text provenance
        timestamptz created_at
    }

    dataset_scans {
        uuid dataset_id PK, FK
        uuid scan_id PK, FK
        text inclusion_status
    }

    model_versions {
        uuid id PK
        text name
        text version UK
        text artifact_key
        text git_commit
        jsonb config
        jsonb metrics
        text status
        timestamptz created_at
    }

    prediction_jobs {
        uuid id PK
        uuid scan_id FK
        uuid model_version_id FK
        uuid requested_by FK
        text status
        int attempt_count
        text error_code
        timestamptz queued_at
        timestamptz started_at
        timestamptz finished_at
    }

    prediction_results {
        uuid id PK
        uuid job_id UK, FK
        text mask_key
        text overlay_key
        text image_key
        jsonb class_pixel_counts
        jsonb confidence_summary
        jsonb geometry
        int inference_ms
        timestamptz created_at
    }

    reviews {
        uuid id PK
        uuid prediction_result_id FK
        uuid reviewer_id FK
        text decision
        text comment
        jsonb correction_key
        timestamptz created_at
    }

    audit_events {
        uuid id PK
        uuid workspace_id FK
        uuid actor_id FK
        text action
        text entity_type
        uuid entity_id
        jsonb metadata
        timestamptz created_at
    }

    users ||--o{ workspace_members : joins
    workspaces ||--o{ workspace_members : contains
    workspaces ||--o{ cases : owns
    cases ||--o{ scans : has
    workspaces ||--o{ datasets : owns
    datasets ||--o{ dataset_scans : contains
    scans ||--o{ dataset_scans : appears_in
    scans ||--o{ prediction_jobs : receives
    model_versions ||--o{ prediction_jobs : runs
    users ||--o{ prediction_jobs : requests
    prediction_jobs ||--o| prediction_results : produces
    prediction_results ||--o{ reviews : receives
    users ||--o{ reviews : writes
    workspaces ||--o{ audit_events : records
    users ||--o{ audit_events : causes
```

### 4.2 Table responsibilities and important rules

#### `users`, `workspaces`, `workspace_members`

Use workspaces as the tenant boundary. Every business record should be reachable through one workspace. Never rely only on a frontend filter to isolate tenants; the API must check membership before reading or writing.

Suggested roles are `owner`, `admin`, `reviewer`, `analyst`, and `viewer`. These are application authorization roles, not database superuser roles.

#### `cases`

The case is a research/clinical container, not necessarily a patient record. It can represent an anonymized subject, study session, or evaluation case. Use an internal UUID as the primary key. If a customer needs their own identifier, store it as `external_ref` and make uniqueness scoped to the workspace.

Avoid storing direct identifiers such as a patient's name, national ID, or raw DICOM identity tags unless there is an explicit privacy and compliance requirement. The initial version should default to pseudonymous cases.

#### `scans`

One case can have multiple scans or modalities. Store metadata such as format, dimensions, voxel spacing, modality, checksum, and de-identification status. The `storage_key` points to a private object, for example:

```text
workspaces/{workspace_id}/cases/{case_id}/scans/{scan_id}/original.h5
```

The SHA-256 checksum provides idempotency. If the same file is uploaded twice, the API can detect it and avoid duplicate processing.

#### `datasets` and `dataset_scans`

Datasets should be first-class objects instead of hard-coded folders. This lets the team record train/validation/test membership, dataset version, provenance, and exclusion decisions. It also avoids accidentally mixing a future clinical dataset with the BraTS demo set.

#### `model_versions`

Each deployed model must be immutable once used by a prediction job. Store the checkpoint artifact key, git commit, configuration, training dataset reference, metrics, and deployment status. A new checkpoint creates a new row; do not overwrite the old row.

#### `prediction_jobs`

Treat inference as a job even when it is synchronous initially. A job has a lifecycle:

```text
queued -> running -> succeeded
                  -> failed
queued -> cancelled
```

`attempt_count`, timestamps, and structured error fields make retries and operations possible. The job references the exact scan and exact model version, so a result remains reproducible after the default model changes.

#### `prediction_results`

Store compact, queryable summaries in JSONB: class pixel counts, confidence summaries, image geometry, and metrics when ground truth exists. Store the generated image/mask/overlay files in object storage and keep their keys here.

The one-to-zero-or-one relationship to `prediction_jobs` prevents a job from silently acquiring multiple competing results. If ensemble predictions are needed later, add a separate `prediction_result_members` table rather than weakening this invariant.

#### `reviews`

Reviews should be append-only observations rather than overwriting the prediction. A reviewer can mark a result `accepted`, `needs_correction`, `rejected`, or `not_reviewable`, and optionally attach a correction artifact. Multiple reviews can be retained for agreement analysis.

#### `audit_events`

Write an event for sensitive actions such as upload, prediction, viewing an artifact, review, export, permission change, and deletion request. Audit rows should be append-only. Do not put secrets or raw scan content in `metadata`.

## 5. Example relational constraints

The production schema should include constraints similar to these:

```sql
-- Illustrative PostgreSQL constraints; manage them through migrations.
create type job_status as enum ('queued', 'running', 'succeeded', 'failed', 'cancelled');
create type member_role as enum ('owner', 'admin', 'reviewer', 'analyst', 'viewer');

alter table workspace_members
  add constraint workspace_members_role_check
  check (role in ('owner', 'admin', 'reviewer', 'analyst', 'viewer'));

alter table scans
  add constraint scans_sha256_check
  check (sha256 ~ '^[0-9a-f]{64}$');

alter table prediction_jobs
  add constraint prediction_jobs_attempt_count_check
  check (attempt_count >= 0);

create unique index cases_external_ref_per_workspace
  on cases (workspace_id, external_ref)
  where deleted_at is null and external_ref is not null;

create index scans_case_uploaded_idx
  on scans (case_id, uploaded_at desc);

create index prediction_jobs_status_queued_idx
  on prediction_jobs (queued_at)
  where status = 'queued';

create index prediction_jobs_scan_idx
  on prediction_jobs (scan_id, finished_at desc);

create index audit_events_workspace_time_idx
  on audit_events (workspace_id, created_at desc);
```

The exact migration syntax depends on the chosen migration tool. For this Python project, Alembic is a natural choice if the schema is maintained with SQLAlchemy. If the application layer moves to TypeScript, Drizzle is a reasonable alternative. Do not mix two migration authorities.

## 6. Data flow

### 6.1 Upload and prediction flow

```mermaid
flowchart TD
    A[React frontend] -->|authenticated upload request| B[Application API]
    B --> C{Member has upload permission?}
    C -->|no| D[403 response]
    C -->|yes| E[Validate type, size, checksum, and de-identification]
    E -->|invalid| F[400 response and audit rejection]
    E -->|valid| G[Create case/scan rows]
    G --> H[Upload original to private object storage]
    H --> I[Create prediction_job queued]
    I --> J{Execution mode}
    J -->|MVP synchronous| K[FastAPI inference service]
    J -->|scale-out| L[Worker claims queued job]
    K --> M[Read object with short-lived access]
    L --> M
    M --> N[Load immutable model_version]
    N --> O[Run SegmentationService]
    O --> P[Write mask, overlay, and image artifacts]
    P --> Q[Write prediction_result and mark job succeeded]
    O -->|error| R[Record structured error and mark failed]
    Q --> S[Append audit event]
    R --> S
    S --> T[API returns job/result summary]
    T --> A
```

### 6.2 Review flow

```mermaid
sequenceDiagram
    participant U as Reviewer UI
    participant API as Application API
    participant DB as Neon Postgres
    participant OBJ as Private Object Storage

    U->>API: Request prediction details
    API->>DB: Check workspace membership
    DB-->>API: Authorized result metadata
    API->>OBJ: Mint short-lived signed URLs
    OBJ-->>API: Signed artifact URLs
    API-->>U: Metadata + temporary URLs
    U->>API: Submit review and optional correction
    API->>DB: Insert review in transaction
    API->>DB: Insert audit event
    API-->>U: Review acknowledged
```

### 6.3 Why the job table matters

The current endpoint returns a prediction in one request. That is acceptable for the demo, but it couples browser request duration to model runtime and provides no durable state when the browser closes.

The job abstraction allows the API to evolve:

- Version 1 can create a job, run it immediately, and return the completed result.
- Version 2 can return `202 Accepted` with a job ID and let the UI poll.
- Version 3 can use a queue/worker and push completion via Server-Sent Events or a realtime channel.

The database contract remains stable across all three versions.

## 7. Neon versus Convex

### 7.1 Neon Postgres

**Advantages**

- Standard PostgreSQL: strong relational constraints, joins, transactions, SQL reporting, and broad tooling.
- Direct fit for the existing Python/FastAPI backend and `pydantic` models.
- Good match for relationships between workspaces, cases, scans, jobs, model versions, reviews, and audit events.
- Neon branches provide isolated development, migration-testing, preview, and staging databases without manually copying a full database.
- Pooled connections are appropriate for application traffic; direct connections can be reserved for migrations and administrative work.
- Autoscaling and scale-to-zero are useful for a low-volume research/demo application, with cold-start latency as a trade-off.
- Easier future interoperability with BI tools, notebooks, Postgres clients, ETL pipelines, and hospital/research integrations.
- Keeps the option open for full-text, vector, and analytical Postgres extensions later.

**Costs and trade-offs**

- We must design API authorization, migrations, indexes, and background jobs ourselves.
- Postgres is more flexible than the application needs, so careless queries or missing tenant filters can create security problems.
- Realtime UI updates are not the default programming model; they require polling, SSE, WebSockets, or a realtime feature.
- The team must manage connection-string separation: pooled for normal application traffic and direct/unpooled for migrations.
- Database storage is not a replacement for an object store for large scan files.

### 7.2 Convex

**Advantages**

- Integrated document-relational database, backend functions, client libraries, and sync engine.
- TypeScript query and mutation functions provide a fast developer experience for a React frontend.
- Reactive queries and WebSocket-based synchronization are convenient for live job status, collaborative review, and dashboards.
- Transactions and generated client APIs reduce some routine API plumbing.
- Very attractive if the entire product becomes TypeScript-first and realtime collaboration is the primary differentiator.

**Costs and trade-offs**

- It introduces a TypeScript backend model alongside the existing Python inference service.
- It is not standard Postgres; SQL-based reporting, conventional relational tooling, and direct integration with Python data workflows are less natural.
- The team would need to define a clean boundary between Convex functions and FastAPI, including authentication, callbacks, job state, retries, and artifact access.
- Large medical files still need object storage; Convex does not eliminate the need for a file lifecycle and retention design.
- Migrating later to standard Postgres would be a larger architectural change than starting with Postgres now.

### 7.3 Decision matrix

| Criterion | Neon Postgres | Convex | Best fit for Neuro |
| --- | --- | --- | --- |
| Existing Python/FastAPI integration | Strong | Requires an additional TypeScript backend boundary | Neon |
| Relational case/scan/job/review model | Excellent | Possible, but document-oriented | Neon |
| SQL analytics and notebooks | Excellent | Less direct | Neon |
| Realtime job/review UI | Requires explicit transport | Excellent by default | Convex |
| Standard ecosystem and portability | Excellent | Lower | Neon |
| Fast React-only product iteration | Good | Excellent | Convex |
| Large scan artifact handling | Requires object storage | Requires object storage | Tie |
| Preview and migration isolation | Strong through branches | Different workflow | Neon |
| Lowest architectural change for this repository | Strong | Weak | Neon |

**Decision:** choose Neon Postgres unless the product is intentionally rewritten as a TypeScript-first realtime application and the Python service becomes a separate, well-defined inference worker. Convex is not wrong; it is simply a less aligned default for the current architecture.

## 8. Security and privacy requirements

This application processes brain scans, so the data model must not be treated as ordinary CRUD data.

### Required from the first persistent version

- Keep all medical artifacts private by default.
- Use short-lived signed URLs instead of public object URLs.
- Enforce workspace membership and role checks in the backend on every read and write.
- Never expose `DATABASE_URL` or storage credentials to the browser.
- Validate file size, extension, MIME type, checksum, and expected HDF5 structure before inference.
- Run de-identification before durable storage where possible; record the status and method.
- Do not log raw scan bytes, signed URLs, access tokens, or direct identifiers.
- Encrypt data in transit and at rest through the selected providers.
- Add retention and deletion workflows rather than relying on manual bucket cleanup.
- Record access, export, review, and deletion events in `audit_events`.
- Use separate Neon branches and credentials for local development, previews, staging, and production.
- Never copy production patient/subject data into development branches without a documented anonymization process.

### Compliance boundary

Adding a database does not by itself make the application HIPAA, GDPR, or institutionally compliant. Before real patient data is used, the team still needs a formal threat model, data-processing agreements where applicable, access-control review, incident procedures, retention policy, backup/restore policy, and an assessment of the hosting region and provider terms.

## 9. Suggested implementation plan

### Phase 0: Establish boundaries

1. Decide whether the first durable object is an anonymized research case or a real patient record. Prefer anonymized research cases initially.
2. Define the workspace roles and the minimum audit events.
3. Decide the object-storage provider and retention policy.
4. Choose one migration authority: Alembic/SQLAlchemy for the current Python backend, or Drizzle if a new TypeScript API owns the schema.

### Phase 1: Persistence without changing inference

1. Provision a Neon project with separate development and production branches.
2. Add `DATABASE_URL` for pooled application queries and a separate direct URL for migrations.
3. Add the minimum tables and indexes.
4. Add an API endpoint that creates a case and scan record and stores the original artifact privately.
5. Keep `SegmentationService.predict_h5()` unchanged at first; give it a temporary/local path or downloaded object stream.
6. Create a `prediction_job`, run inference, write the result metadata and output artifacts, then mark the job complete.
7. Update the frontend to display a stored result by job ID rather than relying only on React memory.

### Phase 2: Authentication and authorization

1. Add an identity provider and map identities to `users` and `workspace_members`.
2. Require authorization at the API boundary.
3. Add audit events for upload, prediction, artifact view, review, export, and deletion.
4. Add rate limits and per-workspace storage/inference quotas.

### Phase 3: Operational robustness

1. Move long-running inference to a worker or queue if request latency becomes unacceptable.
2. Add retries with an idempotency key derived from scan checksum, model version, and inference configuration.
3. Add a job-status endpoint and polling; later add SSE or realtime updates if needed.
4. Add model registry workflows so a model can be promoted, rolled back, or retired without changing historical results.
5. Add monitoring for failure rate, latency, queue age, storage usage, and model version distribution.

### Phase 4: Research and review workflows

1. Add dataset membership and provenance.
2. Add reviewer assignments and correction artifacts.
3. Add evaluation runs that compare predictions with ground truth without modifying production prediction records.
4. Add dashboards for cohort-level metrics and reviewer agreement.

## 10. Proposed API surface

The API should expose domain operations rather than raw database tables:

| Endpoint | Purpose |
| --- | --- |
| `POST /cases` | Create an anonymized case. |
| `GET /cases` | List cases visible to the current workspace member. |
| `POST /cases/{case_id}/scans` | Upload and validate a scan; returns scan metadata. |
| `POST /scans/{scan_id}/predictions` | Create a prediction job for a selected model version. |
| `GET /prediction-jobs/{job_id}` | Read status, error, and result summary. |
| `GET /prediction-results/{result_id}/artifacts` | Return short-lived artifact URLs after authorization. |
| `POST /prediction-results/{result_id}/reviews` | Add a reviewer decision and optional correction reference. |
| `GET /models` | List deployable model versions and metrics. |
| `GET /audit-events` | Admin/auditor view scoped to a workspace. |

The existing `POST /predict` endpoint can remain temporarily for local/demo compatibility, but it should not be the long-term production contract because it has no durable identity, job ID, authorization, or history.

## 11. Final target architecture

```mermaid
flowchart LR
    UI[React frontend] --> API[Authenticated application API]
    API --> DB[(Neon Postgres)]
    API --> OBJ[(Private object storage)]
    API --> AUTH[Identity provider]
    API --> QUEUE[Job queue / worker trigger]
    QUEUE --> INF[FastAPI inference service]
    INF --> OBJ
    INF --> DB
    DB --> REPORTS[Research and operations analytics]
    DB --> AUDIT[Audit and governance]
```

The important architectural rule is that Postgres stores the truth about the application state, while object storage stores the heavy artifacts and FastAPI remains responsible for model inference. This keeps the system queryable, reproducible, secure, and adaptable as Neuro grows beyond a demo.

## 12. Sources

- [Neon Postgres skill guidance](https://neon.com/docs/ai/skills/neon-postgres/SKILL.md)
- [Neon branching](https://neon.com/docs/introduction/branching.md)
- [Neon connection pooling](https://neon.com/docs/connect/connection-pooling.md)
- [Neon scale to zero](https://neon.com/docs/introduction/scale-to-zero.md)
- [Convex documentation](https://docs.convex.dev/)
- [Convex database and realtime tutorial](https://docs.convex.dev/tutorial/overview)
