# Application layers and flows

## Trace frontend evidence

Use `/read-codebase frontend` or `/read-codebase frontend --at S001` on a structural snapshot. The query is read-only. Use `--format markdown` separately for a preview. On FRONTEND_UNAVAILABLE explain that the TS snapshot predates supported extraction. A new structural read or update creates another snapshot. Never substitute current source for historical evidence.

In JSON, follow each request's `via` indices into `data.facts` in order, then cite the request itself. Verify source and target IDs against `nodes` and cite the selected snapshot, file, lines and hash via `evidence`. A null path means no bounded route witness. Check `via_truncated` and `linked_to_ui`. Use `form_at` and `element_at` within the same file to group fields, validation and events. Early exits are guard candidates. Static bindings do not establish execution, validation success or authorization.

Coverage includes named TSX page exports, simple JSX routes, React state, direct handlers, fetch and selected Axios calls. Preserve UNKNOWN bindings, missing methods, dynamic bases and unresolved rewrites. Do not read secrets, run configuration, call a URL or claim a verified backend match. Compare frontend views at two IDs explicitly. The structural diff does not compare UI contracts.

## Inspect backend registrations

Use `/read-codebase backend` or `/read-codebase backend --at S001` for saved structural snapshots. Add `--format markdown` separately for a preview. On BACKEND_UNAVAILABLE explain that the selected Python snapshot lacks supported backend extraction. Never silently rescan a target.

For each `endpoints` entry keep the service declaration, method and path together. The same URL in two applications can refer to different handlers. If `duplicate` is true, present all candidates. Follow `via`, `middleware`, `error_handlers`, `dependencies` and `checks` as indices into this response's `facts`. Use `site` and `evidence` for snapshot-specific paths, lines and hashes. Inspect `calls` for helper links. A direct conditional raise may include `condition` and `branch`. Verify the comparison operator before describing a role check.

Report `unresolved`, `truncated` and coverage limits. This is static FastAPI analysis. Never treat a role comparison as a permission grant, an exception handler as proof an error occurred or a path match as proof a frontend reached a service. For changes inspect the two backend views separately.

## Inspect database evidence

Use `/read-codebase database` or `/read-codebase database --at S001` on a structural snapshot. Use `--format markdown` separately for a preview. On DATABASE_UNAVAILABLE explain that a new structural read or update is needed for this capability. Never rescan in place of an old snapshot query.

Separate model declarations, Alembic upgrade and downgrade operations, and static access sites. `live_schema` is always null. Never imply migrations ran, a write committed, a cache hit occurred or live tables match a model. Do not open target databases, retrieve credentials, import the application or run migration tools.

In `facts`, resolve `source` and optional `target` through `nodes`. Use `site` and `evidence` to cite snapshot, path, inclusive lines and hash. For a handler check `backend` at the same snapshot and follow its static call edges to the data function. Report `unresolved` for ambiguous tables or dynamic statements. Never choose a table by name alone across conflicting models. Compare two database views separately when tracing schema changes.

## Inspect messages and external calls

Use `/read-codebase events` or `/read-codebase events --at S001` with a structural snapshot. Pass `--format markdown` separately for a preview. On EVENTS_UNAVAILABLE explain that a new structural read or update is required. Never silently substitute the active snapshot.

Report publish sites, consumer declarations, retry settings and HTTP calls separately. Resolve `publisher` and `consumer` in `candidates` as zero-based indices into this response's `facts`. Each pair is INFERRED. Check `unresolved` before describing a route. Cite `site` and `evidence` with snapshot, file, line range and hash. To connect a handler or worker to other views, match node IDs within the same snapshot.

Delivery and consumption remain unknown. Never claim the broker received a message, a worker ran, a retry happened or an HTTP call succeeded. Do not contact services to fill gaps. Query each version separately to compare routes.

## Report across application layers

Use `/read-codebase layers` or `/read-codebase layers --at S001` for a single structural snapshot. Pass `--format markdown` separately for contract tables and Mermaid. If a layer is unavailable, report the diagnostic. Keep the selected version and use individual supported views for partial answers.

Follow `clients[].request` into `layers.frontend.facts`. A non-null `contract` indexes `contracts`. An exact method and path suggest a candidate only. Keep origin, rewrites, deployment and payload schemas unknown. Use `endpoint` in `layers.backend.endpoints`, `permissions` in backend facts, `data` in database facts and `events` in event facts. Report observed error branches separately from successful outcomes. Never infer authorization or delivery.

Cite the selected snapshot, path, inclusive lines and file hash from `evidence`. Use the tables if rendering is unavailable. When a diagram is omitted, state its `reason`. Check truncation and gaps before generalizing. Compare versions using separate queries. Indices are local to each response.

## Trace flows and capture more detail

Use `/read-codebase flow "GET /tickets"` or `/read-codebase flow "Daftar tiket" --at S001` to query one saved structural or deep snapshot. Never substitute a scan for a query. Report `structural_only` if branch outcomes are unavailable. An inventory requires a separate structural or deep read.

For a requested `/read-codebase deep` run a full read with no `--profile` flag. This creates a new deep snapshot and includes up to 20 FastAPI traces. Update inherits deep on this lane. A change of depth limits comparison. Check `status` after a failed publication. Keep `--save-reports` outside the skill request string.

Prefer an exact method and path, handler, component or event. For `ambiguous_flow` show the returned candidates and use the service-qualified selector when the intended endpoint is clear, e.g. `"desk/api.py::app POST /tickets"`. For `no_match` or `incomplete_catalog` explain the limitation. Never select a lookalike automatically.

Read `steps` as a static path. Describe `alternatives`, `async_candidates` and `gaps` separately. Cite each `site` and supporting `evidence` with snapshot, path, lines and hash. Resolve IDs through `data.evidence` for flow or `data.graph.evidence` for deep. Preserve unknowns across HTTP, authentication, field binding, commit, publish and consumption. A client status check cannot establish that the server raises that error. Never infer runtime order from source position.

## Assess a proposed change

Use `/read-codebase impact "service/store.py::fetch_rows"` or append `--at S001` for one saved structural or deep snapshot. Pass `--format markdown` separately. The operand selects an exact symbol, node ID or module path. Keep the user's proposal in the conversation. On ambiguous or missing symbols use graph search within the same snapshot. Never silently pick a different target or version.

Describe the proposed edit and checks as PLANNED. The query does not edit, rescan or run tests. Report `direct_callers` and `transitive` separately. Follow each `path` from consumer to dependency. Resolve node IDs and cite snapshot, path, inclusive lines and hash from `evidence`. Keep `references` and `related` distinct from calls. Review `contracts`, `http_candidates` and `async_candidates` without asserting deployment, delivery or execution.

Explain `test_candidates` by their basis. Check import-only candidates before recommending a run. Report assumptions, gaps and truncation. Missing links cannot establish safety. For an actual change, use `diff` and inspect each endpoint snapshot separately. Never combine two versions into one path.
