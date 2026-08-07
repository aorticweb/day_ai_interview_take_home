# Secret Santa

A small web service that runs a family's yearly Secret Santa gift exchange. It
covers all three parts of the exercise:

1. **Part 1 (the draw)**: every active member of a group is Secret Santa for
   exactly one other member; each person gives once and receives once, and
   nobody draws themselves.
2. **Part 2 (no repeats within 3 years)**: a giver cannot draw the same
   receiver they had in either of the two previous years, so the same pairing
   occurs at most once every 3 years.
3. **Part 3 (immediate family)**: members of the same *exclusion group*
   (spouse, parents, children) never draw each other, in either direction.

The service is a FastAPI application backed by SQLite, with groups and draws
persisted across restarts, membership that can change between years and a
draw per year that can be inspected, deleted or re-run.

## Quickstart

Requires macOS or Linux (Windows works via WSL). Everything is driven by
[uv](https://docs.astral.sh/uv/) and a Makefile:

```bash
make install   # installs uv if missing, then Python 3.12 + .venv + all dependencies
make run       # start the API on http://127.0.0.1:8000 (migrations apply automatically)
make test      # run the full test suite
```

If you'd rather not use `make`: `bash scripts/install.sh` then
`uv run uvicorn secret_santa.main:app --reload`.

Interactive API docs are served at <http://127.0.0.1:8000/docs> once the
server is up. The same spec is committed as [`openapi.yaml`](openapi.yaml).

### All Makefile targets

| Target | What it does |
|---|---|
| `make install` | Bootstrap uv, Python 3.12, `.venv` and all dependencies (idempotent) |
| `make run` | Start the API server with auto-reload |
| `make test` | Run the test suite (unit + integration + e2e); fails under 95% line coverage |
| `make check` | Lint (flake8, black, isort in check mode) then test (what CI would run) |
| `make format` | Auto-format with black + isort |
| `make openapi` | Regenerate `openapi.yaml` from the app |
| `make client` | Regenerate the Python API client in `clients/python` from the spec |
| `make scenario` | Run the live-server scenario script (needs `make run` in another terminal) |
| `make migrate` | Apply pending DB migrations by hand (the server also does this at startup) |
| `make migration m="…"` | Autogenerate a new Alembic migration |
| `make clean` | Remove caches, local databases and the virtualenv |

### Configuration

| Environment variable | Default | Purpose |
|---|---|---|
| `SECRET_SANTA_DB_URL` | `sqlite:///./secret_santa.db` | Database location |
| `SECRET_SANTA_LOG_LEVEL` | `INFO` | Log level for the app's stdout logging |
| `SECRET_SANTA_BASE_URL` | `http://127.0.0.1:8000` | Server address used by `make scenario` |

## API tour

A minimal end-to-end session with `curl`, copy-pasteable as-is (`jq` is used
to capture the ids each step needs):

```bash
# 1. Create a group with its initial members, capturing ids for later steps
GROUP=$(curl -s -X POST http://127.0.0.1:8000/groups \
  -H 'Content-Type: application/json' \
  -d '{"name": "Smith family", "member_names": ["Ann", "Al", "Ben", "Bea"]}' | jq -r .id)
ANN=$(curl -s http://127.0.0.1:8000/groups/$GROUP | jq -r '.members[] | select(.name == "Ann").id')
AL=$(curl -s http://127.0.0.1:8000/groups/$GROUP | jq -r '.members[] | select(.name == "Al").id')

# 2. Membership changes between years
CODY=$(curl -s -X POST http://127.0.0.1:8000/groups/$GROUP/members \
  -H 'Content-Type: application/json' -d '{"name": "Cody"}' | jq -r .id)
curl -s -X DELETE http://127.0.0.1:8000/groups/$GROUP/members/$CODY -w '%{http_code}\n'
# Re-adding the name "Cody" later reactivates the same person (same id, history intact).

# 3. Part 3: mark an immediate family so its members never draw each other
curl -s -X POST http://127.0.0.1:8000/groups/$GROUP/exclusions \
  -H 'Content-Type: application/json' \
  -d "{\"name\": \"The As\", \"person_ids\": [\"$ANN\", \"$AL\"]}" | jq

# 4. Run the draw (year optional; defaults to the current year)
curl -s -X POST http://127.0.0.1:8000/groups/$GROUP/assignments \
  -H 'Content-Type: application/json' -d '{"year": 2026}' | jq

# 5. Inspect or delete a year's draw
curl -s http://127.0.0.1:8000/groups/$GROUP/assignments/2026 | jq
curl -s -X DELETE http://127.0.0.1:8000/groups/$GROUP/assignments/2026 -w '%{http_code}\n'
```

Full endpoint list:

| Method & path | Purpose |
|---|---|
| `GET /health` | Liveness probe |
| `POST /groups` | Create a group, optionally with its initial members |
| `GET /groups/{group_id}` | Group page: members (active + inactive), drawn years, exclusion-group count |
| `POST /groups/{group_id}/members` | Add a member; re-adding a removed name reactivates that person |
| `DELETE /groups/{group_id}/members/{person_id}` | Remove a member from future draws (soft delete; history kept) |
| `POST /groups/{group_id}/exclusions` | Create an exclusion group (an immediate family) from person ids |
| `GET /groups/{group_id}/exclusions` | List the group's exclusion groups |
| `GET /groups/{group_id}/exclusions/{exclusion_group_id}` | Fetch one exclusion group |
| `POST /groups/{group_id}/exclusions/{exclusion_group_id}/members` | Add a person to an exclusion group |
| `DELETE /groups/{group_id}/exclusions/{exclusion_group_id}/members/{person_id}` | Remove a person (a family of fewer than 2 is rejected) |
| `POST /groups/{group_id}/assignments` | Run the draw for a year; replaces that year's previous draw (returns 200, an idempotent replace rather than a creation) |
| `GET /groups/{group_id}/assignments/{year}` | View a year's draw |
| `DELETE /groups/{group_id}/assignments/{year}` | Delete a year's draw |

Errors are consistent JSON, `{"error": "GroupNotFound", "detail": "…"}`,
with 404 for missing resources, 409 for conflicts (e.g. adding an already
active member) and 422 for requests that cannot be satisfied (duplicate
names, infeasible draws, group-size limit). When a draw is infeasible the 422
detail names **every** member who has no allowed recipient, and the previous
draw for that year is left untouched.

Many of the CRUD endpoints (deleting a year's draw, editing exclusion-group
membership, the group page) are nice-to-haves rather than strict requirements
of the problem statement, but they make the system easier to test and to
demonstrate end to end.

## Generated client & live scenario

`clients/python` is a typed Python client **generated** from `openapi.yaml` by
[openapi-python-client](https://github.com/openapi-generators/openapi-python-client)
(`make client` regenerates it; it is installed into the venv as a dev
dependency). Nothing in it is hand-written.

[`scripts/scenario.py`](scripts/scenario.py) uses that client against a live
server to walk a 20-step story covering every endpoint and most error cases:
two families exchange gifts for two years, membership churns and then a
marriage into the other family makes the third year's draw **provably
infeasible**: the draw fails with a 422 naming the stuck member, the
exclusion group is edited and the third year passes. Run it with:

```bash
make run                      # terminal 1
make scenario                 # terminal 2
```

## Design notes & trade-offs

### Architecture

```
src/secret_santa/
├── main.py                  # composition root: the only module that knows concrete classes
├── api/                     # FastAPI routes, request/response schemas, error → HTTP mapping
├── services/secret_santa.py # orchestration: builds draw constraints, calls storage + assigner
├── domain/
│   ├── models.py            # frozen dataclasses: Person, SantaGroup, ExclusionGroup, Assignment
│   └── assigner/            # the draw algorithm behind an Assigner protocol
└── db/
    ├── interfaces.py        # Storage protocol: one frozen request dataclass per method
    └── sqlalchemy/          # SQLAlchemy implementation, engine setup
migrations/                  # Alembic migrations (applied automatically at startup)
tests/                       # unit / integration / e2e (see below)
```

Ports and adapters: `SecretSantaService` depends on two `typing.Protocol`
interfaces, `Storage` and `Assigner`, and never on their implementations.
Only `main.py` wires `SqlAlchemyStorage` and `BacktrackingAssigner` together,
so either can be swapped (or faked in tests, structurally, without
inheritance). Every `Storage` method takes a single frozen request dataclass,
so a method can grow new optional fields without breaking its callers.

### The draw algorithm

The assigner is a pure function: `assign(member_ids, forbidden, rng) →
{giver: receiver}`. All three parts of the exercise are expressed as one
constraint shape, `forbidden: dict[PersonId, set[PersonId]]`, built by the
service layer:

- **Part 1** is the self-ban (always applied) plus the permutation property.
- **Part 2** adds each giver's receivers from the previous `LOOKBACK_YEARS = 2`
  years. "The same Secret Santa at most once every 3 years" is read as: a
  pairing drawn in year N is forbidden in years N+1 and N+2 and legal again
  in N+3.
- **Part 3** adds every ordered pair within each exclusion group (symmetric,
  unioned across overlapping groups).

The implementation is **randomized backtracking**: order givers
most-constrained-first (MRV), shuffle each candidate list with an injected
`random.Random`, then depth-first search with backtracking. Unlike
shuffle-and-retry, this is *complete*: it finds a valid draw whenever one
exists and reports infeasibility definitively otherwise. Randomness lives
only in the tie-breaks, so a seeded rng reproduces a draw exactly (which the
tests exploit).

Worst-case time is exponential, O(n!) in the number of participants, but
hitting it requires adversarial constraint patterns far from family-scale
reality; typical draws resolve in microseconds. As a backstop, group size is
hard-capped at `MAX_GROUP_SIZE = 10_000`, enforced at creation and when
adding members; it is unlikely a family has more than 10 000 members, and
the cap keeps the worst case bounded in practice. More efficient assignment
algorithms exist (e.g. **Hopcroft-Karp** bipartite matching); because the
assigner sits behind the `Assigner` protocol, swapping the implementation is
a one-line change in the composition root.

A diagrammed walkthrough of the algorithm lives in
[`src/secret_santa/domain/assigner/BACKTRACKING.md`](src/secret_santa/domain/assigner/BACKTRACKING.md).

### Data & semantics

- **Membership over the years**: removing a member is a soft delete
  (`active = false`); they leave future draws but their assignment history
  survives and still counts for the 3-year rule. Re-adding the same name
  reactivates the same person (same id). Names are unique per group.
- **Redraw replaces**: re-running a year's draw atomically replaces the
  previous one (delete + insert in one transaction). A failed draw changes
  nothing.
- **UUID ids everywhere**; `created_at`/`updated_at` are maintained by the
  database (SQLite triggers for update timestamps) and deliberately not
  exposed on domain models.

### Storage & concurrency

The prompt says the app may be used by many users at once. **SQLite** was
chosen for simplicity (zero setup, ships with Python), but also deliberately:
it pushes state complexity onto a SQL engine, taking on invariants the app
would otherwise have to enforce itself in memory. **FastAPI** provides basic
concurrency at the request level out of the box (each request runs on a
worker thread from Starlette's threadpool with its own SQLAlchemy session),
plus validation and OpenAPI documentation for free. Concretely:

- Every mutating storage method is one transaction (commit or roll back), so
  partial writes are never observed and a redraw replaces atomically.
- Unique constraints back up every read-then-write check
  (`(group_id, name)` on members, `(group_id, year, giver_id)` on
  assignments, `(exclusion_group_id, person_id)` on exclusion membership),
  so two racing requests cannot corrupt state: the loser's `IntegrityError`
  is translated into the same domain error a sequential check would have
  produced.
- Two concurrent draws for the same year both succeed with last-write-wins,
  which is exactly the documented "re-draw replaces" semantics.

The endpoints are written as plain sync functions, but we could switch to
async Python: every endpoint except the assign endpoint is I/O limited, not
CPU limited (they do nothing but talk to the database), so `async def`
routes with an async driver (SQLAlchemy's asyncio support plus `aiosqlite`
or `asyncpg`) would serve more concurrent requests per worker. The assign
endpoint is the exception; the backtracking search is CPU work, which is
exactly what the current threadpool model handles well, so it would stay
off the event loop either way.

The known limitation is write concurrency: SQLite allows only one writer at
a time (writers serialize; heavy write load means lock contention). That
fits this workload (draws are per-family and rare) but would not hold up
under many concurrent writers. In practice we could easily swap in Postgres:
the `Storage` protocol hides the engine, the schema is managed by Alembic
and SQLAlchemy speaks both, so the change is a connection URL and a driver
dependency, leaving service and API code untouched.

### Failure modes

The database is a single point of failure: the app relies entirely on it for
state, so when the database is down the app is unavailable. In a real
deployment with real users we could add read replicas so reads survive a
primary failure; writes would still need a failover story. This failure mode
is tested (`tests/integration/test_db_unavailable.py`): data endpoints
return 503 Service Unavailable during an outage (a dependency outage, not a
bug, so not a 500), `GET /health` stays up (it reports process health, not
database health), the first request after the database returns succeeds
with no restart and an app pointed at an unreachable database fails fast
at startup.

### Future work: async draws

Draws are computed inline: the draw runs synchronously inside
`POST /assignments`, which is fine at this scale (memory and time are more
than sufficient). Under heavier load it could become an async process: the
endpoint returns **202 Accepted**, the draw is computed in the background,
and a webhook notifies users when it completes. We could even trigger a
recomputation of the current year whenever a person is added to or removed
from a group, with debouncing so adding several people in a row does not
cause pointless recomputes.

### Migrations

Schema is managed by Alembic (`migrations/`). The app applies pending
migrations at startup, so a fresh checkout needs no manual database steps;
`make migrate` / `make migration m="…"` are there for hand-driven work.

## Tests

`make test` runs 134 tests in a few seconds at ~99% line coverage (the
target enforces a 95% floor), layered like the code:

- **Unit**: the backtracking assigner (validity and completeness across many
  seeds, determinism under a fixed seed, tight-but-feasible cases that
  shuffle-and-retry would flake on, infeasibility reporting), the storage
  validation helpers and `SecretSantaService` against in-memory fakes,
  including assertions on the exact constraint sets built for Parts 2 and 3.
- **Integration**: every API endpoint through FastAPI's test client on a
  real migrated database; the SQLAlchemy storage contract, one file per
  operation; a drift guard that fails if `openapi.yaml` is out of date with
  the app.
- **End-to-end**: one multi-year journey per part of the exercise. Parts 2
  and 3 use groups sized so the constraint history forces a *unique* valid
  draw in year 3, making the assertions deterministic without seeding.
- **Live**: `make scenario` (above) exercises the running server through the
  generated client.

Run a subset with pytest directly: `uv run pytest tests/unit`,
`uv run pytest tests/integration` or `uv run pytest tests/e2e`; narrow
further with `-k <pattern>`.
