# Release evidence gate v2

The read-only manual Release Gate now requires six workflows and twelve jobs for one exact main commit. This supersedes the earlier five-workflow / eleven-job procedure in PRODUCTION_READINESS.md. It additionally requires the real non-root backend image build and liveness test, encrypted archive round-trip, offline off-site boundary, backup scheduler preview, actual backup/restore, authenticated MLOps lifecycle (including bounded inference load), database authentication and monitoring delivery exercises.

1. Select the intended main SHA. Wait for CI and Secret Scanning. Kubernetes Runtime Validation runs on relevant changes and nightly at 02:15 UTC; manually dispatch it on main if matching evidence is absent. The full runtime drill remains mandatory.
2. Manually dispatch Kubernetes Rollback Validation, Disaster Recovery Validation and Backend Container Runtime on that same main SHA if successful matching runs are absent. Path-filtered or scheduled workflows may not have run automatically. If main changes, restart the evidence collection for the new candidate; never reuse an older SHA.
3. Dispatch Release Gate on main only after all six workflows have passed. Review its artifact, exact run IDs and attempt numbers. Missing, skipped, duplicate, pending or failed required steps block automated evidence. A failed gate does not promote or deploy anything.
4. Review the separate operational checklist and obtain human release approval. A passed gate is CI evidence only, not production approval, live provider load, off-site storage verification or proof of production RPO/RTO.

No existing test is removed. No branch protection, production credential, deployment or paid infrastructure is changed. The new rules are validated by offline policy tests before merge; the full gate requires actual matching main runs and a manual dispatch.
