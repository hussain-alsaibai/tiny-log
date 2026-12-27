# Changelog

All notable changes to tiny-log are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- **`TraceContext.child()`** — a nested span in the same trace. Two same-level
  blocks under one root both reported the root as their caller, so a trace
  viewer drew them as siblings even when the nesting was real. `child()` keeps
  the trace id, sampling flags and `tracestate` and mints only the span id;
  `child(span_id=...)` is explicit for the case where the id is known upstream.
- 8 tests in `tests/test_tiny_log_v060_trace.py` (`TestChildSpans`). The
  reparenting test fails when `parent_span_id` is left unset, which is the
  bug this method exists to make impossible.

### Fixed
- README test table said 98 tests and 20 in the trace file; the suite is 106
  and that file holds 28.
- The `redact` extra could never install. `pyproject.toml` declared
  `redact = ["tiny-secret-mask"]`, but that name is not on PyPI, so the
  resolver failed with "tiny-secret-mask was not found in the package
  registry". The extra now names a direct reference to the sibling repo,
  and the 0.5.0 changelog entry that described the broken form is
  corrected to match. Core still has zero required dependencies; only the
  optional extra gains a dependency, and it is one we own.

## [0.8.4] - 2026-11-29

### Docs

- **`llms.txt` claimed "Current version: 0.5.0" and the README badge said
  0.6.0, while the code was 0.8.3.** Four releases of history were missing
  from the file whose entire purpose is telling an agent what the library is
  now — so an agent reading it would write `configure(redact=True)` believing
  it degrades quietly, which 0.7.0 made a hard failure by design.

  The file now names 0.8.3 and carries the documented history from 0.6.0
  through 0.8.3: W3C trace context, the fail-closed redaction change,
  `TextFormatter` rendering all extras, and the three 0.8.x fixes.

- `test_version_consistency.py` gains `TestDocumentedVersions`: the README
  badge, the `llms.txt` version line, and the presence of a history entry for
  the current minor line. Both new assertions fail against the stale values.

  The gap is structural: the existing test compared `pyproject.toml` to
  `__version__`, both of which are consumed by the build, and neither of which
  is what a reader looks at.

## [0.8.3] - 2026-11-24

### Fixed — `bytes_human` chose the unit before it rounded

Rounding was applied *after* the unit was picked, so a value one step below a
boundary printed a number that contradicted its own suffix:

| input | 0.8.2 | 0.8.3 |
|---|---|---|
| `bytes_human(1023.9999)` | `1024.0 B` | **`1 KB`** |
| `bytes_human(1048575.99)` | `1024.0 KB` | **`1 MB`** |
| `bytes_human(1023.6, precision=0)` | `1023 B` | **`1024 B`** → `1 KB` |
| `bytes_human(float("inf"))` | `OverflowError` | **`inf B`** |

`"1024.0 B"` is a 1024x error for any caller that strips the suffix and parses
the number — the exact kind of telemetry string a dashboard charts without
looking at the unit. A value that rounds up to 1024 now promotes to the next
unit instead. `precision=0` now **rounds** (`f"{v:.0f}"`) instead of truncating
via `int(v)`: an explicit precision of zero is still a rounding request.

### Fixed — `bytes_human` raised `OverflowError` on infinity

The function advertised a NaN guard; infinity is the other non-finite float and
reached `int(value)` unguarded. A field formatter must never raise inside a
logging call, so `inf`/`-inf` now render as `"inf B"` / `"-inf B"`.

### Fixed — `SamplingHandler` silently ignored an integer level key

`SamplingHandler(rates={logging.DEBUG: 0.0})` stored the key `"10"` and looked
it up as `"DEBUG"`, so the rate read back as the default `1.0` and **every**
DEBUG record was kept. An integer level — the form the stdlib itself uses — is
now normalised to its level name in both the constructor and `set_rate()`.

`tests/test_v083_bytes_and_sample_keys.py` adds 13 cases; 8 are red against
0.8.2. Full suite: 140 passed, 16 skipped.

## [0.8.2] - 2026-11-21

### Fixed (perf) — `MemoryHandler` evicted in O(capacity) per record

`MemoryHandler` is the "keep the last N records for the error report" buffer,
which is precisely the handler that runs during a log flood — the one moment
logging has to be cheapest. It held a plain `list` and called `pop(0)` on
every record past capacity, shifting the entire buffer each time. That is
quadratic in total work: cost per record grows with the buffer size.

| emits (one pre-built record) | capacity 1,000 | capacity 50,000 |
|---|---|---|
| 200,000 (before) | 0.07s | **1.41s** |
| 200,000 (after) | 0.04s | **0.04s** |

Now backed by `deque(maxlen=capacity)`, which evicts the oldest entry in O(1).
Retention, ordering, `records()`, `last()`, and `dump()` are unchanged.

Also: `capacity=0` (or negative) silently dropped every record; it now raises
`ValueError`. And `capacity` is readable as a property instead of a private
attribute.

`tests/test_v082_memory_handler_ring.py` adds 7 cases — including a per-emit
cost comparison that fails by an order of magnitude on the old shape rather
than passing on a small benchmark. 3 of the 7 are red against 0.8.1.

## [0.8.1] - 2026-11-20

### Fixed (docs) — the install line named a package that does not exist

`llms.txt` told an agent to run `pip install tiny-log`, which fails with
*no matching distribution*: **the name is not on PyPI at all**. The README was
correct the whole time (`pip install git+https://...`); only the file written
for the agent reader was wrong, and an agent cannot tell a 404 from a missing
library. The line now uses the git URL and says "unpublished" explicitly.

`test_install_claim.py` was not the gap — `test_llms_drift.py` was: it asserts
the version header and the API list, and never asserted the one line a reader
acts on. `test_install_claim.py` adds that, and is red against the previous
file. The online half (resolving the name on the index) is opt-in via
`NETWORK_TESTS=1` so CI without network is not a false red.

## [0.8.0] - 2026-11-09

### Fixed

- **`TextFormatter` silently dropped every `extra=` field except three
  hardcoded ones.** The JSON formatter emitted all of them; the text
  formatter rendered `request_id`, `user_id` and `trace_id` and discarded the
  rest. So `log.info("request", extra={"latency_ms": 42})` carried
  `latency_ms` in production and lost it on a developer's terminal - which is
  where you were looking while debugging. Nothing raised; the field was just
  absent from the line.

  All extras are now rendered. Strings stay unquoted (`user=alice`),
  everything else uses `repr` so `cache_hit=None` and `cache_hit="None"` are
  distinguishable. Stdlib record attributes and private (`_`-prefixed) keys
  are still excluded, and the old behaviour is available as
  `TextFormatter(extras=False)`.

- `configure(json=False)` produces a logger whose visible fields are now the
  same set as `configure(json=True)`, which is what "same log call, two
  formats" has to mean.

### Added

- 11 regression tests in `test_v080_text_extras.py`; **7 fail against 0.7.0**
  (the 4 that pass on both are the control paths).

## [0.7.0] - 2026-11-09

### Changed (breaking)
- **`configure(redact=True)` raises `RedactionUnavailable` when the redaction
  bridge cannot be loaded**, instead of catching `ImportError` and returning a
  working logger that writes credentials in the clear. Callers who want logs
  without redaction call `configure(redact=False)` explicitly.
- Also raises when `tiny_secret_mask` imports but exposes no mask function —
  previously the filter was installed anyway and passed everything through.

### Added
- `RedactionUnavailable` exception, whose message names both the install
  command and the `redact=False` opt-out.
- `TestRedactFailsClosed` (2 tests); the first fails against 0.6.0.

## [0.6.0] — 2026-11-02

### Added
- **W3C trace context.** `TraceContext` binds `trace_id`, `span_id`,
  `parent_span_id`, `flags` and `tracestate` to the current log scope, so
  every record emitted inside the context carries them. `as_headers()`
  returns the `traceparent` (and optional `tracestate`) for an outgoing
  request. `TraceContext.from_headers()` continues an incoming trace.
- **`parse_traceparent()` / `inject_traceparent()`** as standalone helpers,
  plus `new_span_id()` (16 hex) and `new_w3c_trace_id()` (32 hex). The
  existing `new_trace_id()` keeps its 24-hex OpenTelemetry display form.
- **`tests/test_tiny_log_v060_trace.py`** — 20 tests covering parsing,
  injection, trace continuity and scope binding. Verified to fail (3) when
  the trace-continuity guard is removed.

### Fixed
- **Trace continuity in `as_headers()`.** The implementation this was
  ported from built the outgoing header by calling `inject_traceparent()`
  without a `trace_id`, which minted a *fresh* trace id. Every outgoing
  request therefore landed in a different trace from the log records it
  was issued alongside — the opposite of what the class promises. The
  header now carries the context's own trace id, so the caller's span
  becomes the parent of the downstream request.

### Changed
- CI now runs `tests/test_tiny_log_v060_trace.py` across Python 3.8-3.12.

## [0.5.2] — 2026-10-26

### Fixed
- `TinyLogAsync` no longer crashes on Python 3.8. The async wrapper called
  `asyncio.to_thread`, which was only added in **Python 3.9**, while the
  package declares `requires-python = ">=3.8"` and CI runs on 3.8. Every
  `TinyLogAsync` call raised `AttributeError: module 'asyncio' has no
  attribute 'to_thread'`. The new `_run_in_thread()` helper uses
  `asyncio.to_thread` when available and falls back to the equivalent
  `loop.run_in_executor(None, ...)` call on 3.8.

### Added
- `tests/test_tiny_log_v052_py38.py` — regression coverage that hides
  `asyncio.to_thread` to simulate a 3.8 interpreter. Verified to fail
  against the pre-fix code (3 failed) and pass after (4 passed).

### Changed
- CI now runs the new test file.
- Bumped `__version__` and `pyproject.toml` to `0.5.2`.

## [0.5.1] — 2026-10-12

### Fixed
- `redact_value(v, key=k)` now also accepts an optional `key=` so
  `redact_payload` can forward the field name. Without the key, a
  plain string under ``password``/``token``/``secret``/``api_key`` was
  not being redacted because content-only rules look for JWTs and
  bearers, not for opaque short strings.
- `RedactFilter.filter` now uses the same content-first, key-fallback
  strategy. A string extra like ``password="hunter2"`` is now masked
  to ``"[REDACTED:password]"``; a string extra that already contains a
  JWT/bearer/AWS-key is still masked by content.
- Test fixtures updated to use realistic secret patterns (a full
  ``eyJ…`` JWT) instead of the placeholder ``abc.def.ghi`` that the
  default `tiny_secret_mask` rules do not match.

### Notes
- 16/16 v0.5.x tests pass; total suite 38/38.
- No API break. `redact_value(v)` still works without `key=`.

## [0.5.0] — 2026-10-05

### Added
- `configure(redact=True)` — opt-in secret redaction bridge via
  `tiny_secret_mask` (v0.2.0+). When enabled, every handler gets a
  `RedactFilter` that scrubs string extras and dict/lists extras before
  the formatter sees them. The JSON formatter also gets the
  `install_json_default()` bridge so `REDACT` sentinel values
  serialise as `"[REDACTED]"`.
- New module `tiny_log_v050.py` (sidecar, zero required deps):
  - `get_redactor()` — returns the active `SecretMask` or None
    if `tiny_secret_mask` is not installed.
  - `redact_value(v)` — single-value redaction (string, dict, list, or
    passthrough).
  - `redact_payload(payload)` — recursive payload redaction.
  - `install_json_redact_bridge()` — bridge to `json.JSONEncoder`.
  - `RedactFilter` — `logging.Filter` subclass that mutates record
    extras in place.
  - `safe_log(logger, level, msg, *args, extra=..., redact=True)` —
    drop-in replacement for `logger.log()` that scrubs the rendered
    message (catches interpolated secrets).
- 18 new tests in `tests/test_tiny_log_v050.py` covering payload
  redaction, the filter, the JSON bridge, and the safe_log helper.

### Changed
- Bumped `__version__` to `0.5.1`.
- `configure()` now accepts `redact: bool = False` and
  `redact_keys: list | None = None` keyword arguments. Both default
  to off, so existing callers see no behaviour change.
- Added optional `redact` extra that pulls in `tiny-secret-mask`. Neither
  name is on PyPI, so the extra is pinned to a direct reference:
  `pip install "tiny-log[redact] @ git+https://github.com/hussain-alsaibai/tiny-log.git"`.

### Notes
- `tiny_log` core stays at **zero dependencies**. The redaction
  bridge is a sidecar file; `configure(redact=True)` only does work
  if `tiny_secret_mask` is importable.
- The `redact_keys` parameter is accepted but currently a no-op
  (reserved for v0.5.1). Use the default key heuristic via
  `SecretMask.mask_dict()` for now.
- Combined suite is now 38 tests (20 v0.4.0 + 18 v0.5.0).

## [0.4.0] — 2026-09-08

### Added
- Async logging via `TinyLogAsync`.
- Sampling handler (`sample_rate=...`).
- `log_call` / `log_call_async` decorators.
- Field formatters (`color()`, `json_field()`, `bytes_human()`).
- `ColoredString` for ANSI-coloured log fields.

## [0.3.0] — 2026-08-04

### Added
- Async logging primitives, sampling handler, attach decorator,
  field formatters.

## [0.2.0] — 2026-07-10

### Added
- `LogContext` for correlation IDs, bound loggers,
  `log.bind()`, file rotation wrapper.

## [0.1.0] — 2026-06-25

### Added
- Initial release: `configure`, `get_logger`, `JsonFormatter`,
  `TextFormatter`, `LogContext`.
