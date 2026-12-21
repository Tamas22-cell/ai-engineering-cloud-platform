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
