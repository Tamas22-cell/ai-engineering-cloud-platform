# FinOps and Automation Hub controls

FinOps compares the authenticated user's measured rolling 30-day RAG completion cost estimate with a session-local USD budget and warning threshold. Partial pricing coverage is reported as unavailable. The comparison does not include infrastructure invoices, embeddings or unrecorded provider usage and cannot enforce a provider quota or send alerts. The dashboard remounts on access-token changes to discard old report and invoice state. Budget settings reset on remount.

Automation Hub has an explicit, read-only dependency check against the existing /health/integrations endpoint. It displays the latest Redis connectivity result and whether Langfuse credentials are configured, with a client-side timestamp. It does not expose credentials, verify Langfuse trace delivery, test n8n or MCP connectivity, or execute remote workflows.

Unit tests cover budget thresholds, invalid values and incomplete pricing coverage. Live authenticated production interactions still require verification.
