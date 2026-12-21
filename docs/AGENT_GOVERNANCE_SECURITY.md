# Agent Control and AI Governance safeguards

- Unified agent messages and approval tasks reject empty, whitespace-only and over-4000-character input.
- Approval decisions accept actual JSON Booleans, not coerced strings or integers.
- Direct multi-agent execution remains forbidden; unreachable execution code was removed.
- Prompt A/B comparison requires distinct versions and nonblank role/task.
- The approval UI prevents overlapping requests in one mounted panel, confirms execution explicitly, clears stale execution output, and distinguishes unloaded history from zero records.
- The existing server-side owner-scoped, time-limited, single-use approval remains authoritative.

The new regression tests exercise request models and mocked approval execution; they do not prove real database concurrency, independent multi-party approval, or live production authorization. The current approval process is not a two-person control. No actual agent or external model is invoked by these tests.

## Privacy and error-log hardening

Overlapping PII matches are merged using original-text offsets before masking, so one match cannot hide a longer sensitive span. The unified agent logs the exception class rather than raw provider errors or tracebacks. The regression fixtures are synthetic and do not send prompts to external services. These controls cover the existing detector patterns and this logging path only; they do not establish comprehensive secret detection, prompt-injection prevention or production data-loss prevention.

## Agent execution reliability (2026-12-21)

Unified and quantum agent API calls now have a 150-second application-level asyncio deadline, including unified agent tool discovery. A completed assistant text result is required; explicit tool error messages, unresolved final tool calls and empty answers cannot be reported as success. Unified telemetry uses an explicit success flag and is best-effort so monitoring failures cannot replace valid responses or original errors. Timeouts return 504, invalid results 502, and provider failures return sanitized errors. No request-level automatic retry or fallback model is introduced. Async cancellation does not guarantee termination of blocking worker threads or cancellation of external provider billing. Tool outputs marked successful by a provider are not independently verified for correctness. Tests use synthetic graph responses; no live provider or production load verification was performed.
