# AI Engineering Cloud Platform - Disaster Recovery

## 1. Recovery Objectives

Proposed operational targets:

| Metric | Target |
|--------|--------|
| Recovery Point Objective (RPO) | 24 hours |
| Recovery Time Objective (RTO) | 4 hours |
| Backup Frequency | Daily |
| Daily Backup Retention | 30 days |
| Recovery Drill | Quarterly |

These are proposed targets, not verified guarantees.

## 2. Critical Assets

- PostgreSQL application data.
- pgvector document embeddings.
- Model registry and experiment records.
- User authentication records.
- Infrastructure configuration.
- AI benchmark datasets.
- Deployment configuration.
- Securely stored credentials.

## 3. PostgreSQL Backup

Local Docker Compose environment:

```powershell
New-Item -ItemType Directory -Force backups | Out-Null

docker compose exec -T postgres pg_dump -U postgres -d aiplatform -Fc -f /tmp/aiplatform.dump

$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"

docker compose cp postgres:/tmp/aiplatform.dump "backups/aiplatform-$Stamp.dump"

Get-FileHash "backups/aiplatform-$Stamp.dump" -Algorithm SHA256
```

Store backups securely outside the repository.
Encrypt production backups and restrict access.
Verify backup command exit codes before proceeding.

## 4. PostgreSQL Recovery Drill

Restore into an isolated verification database.

```powershell
$Backup = Get-ChildItem backups/*.dump |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

$RestoreDB = "aiplatform_restore_$(Get-Date -Format yyyyMMddHHmmss)"

docker compose cp $Backup.FullName postgres:/tmp/restore.dump

docker compose exec -T postgres createdb -U postgres $RestoreDB

docker compose exec -T postgres pg_restore --exit-on-error -U postgres -d $RestoreDB /tmp/restore.dump

docker compose exec -T postgres psql -U postgres -d $RestoreDB -c "\dt"
```

Never overwrite the active production database
during a recovery drill.

## 5. Recovery Verification

- Verify backup checksum.
- Confirm successful restore exit status.
- Check database tables and extensions.
- Compare expected record counts.
- Verify vector data integrity.
- Validate authentication and application connectivity.
- Record actual recovery duration.

## 6. Infrastructure Recovery

1. Recover repository configuration from GitHub.
2. Restore securely stored environment variables.
3. Rebuild verified container images.
4. Restore PostgreSQL.
5. Reinitialize Redis where appropriate.
6. Redeploy application services.
7. Verify health and readiness endpoints.
8. Validate critical application workflows.

## 7. AI System Recovery

- Restore model registry metadata.
- Recover versioned adapter artifacts.
- Validate artifact checksums.
- Restore embedding provider configuration.
- Execute retrieval and generation benchmarks.
- Run AI quality and regression gates.
- Require approval before model promotion.

## 8. Hosted Environment Recovery

Use the configured Render and Vercel recovery
and deployment mechanisms.

Production database backup availability,
retention and restore procedures must be
verified against the selected hosting plan.

## 9. Historical Verification

A local PostgreSQL backup and isolated restore
drill passed on 2026-11-25.

A second local drill passed on 2026-12-20: custom-format pg_dump, copy to local storage, isolated pg_restore with --exit-on-error, and a query returning 18 public tables. The temporary restore database was then removed. The active database was not replaced.

These drills establish local restore execution, not full row-level integrity, off-site backup availability, measured RPO/RTO, or production recovery capability.

## 10. Outstanding Tasks

- Automated scheduled backups.
- Encrypted off-site backup storage.
- Production restore drill.
- Measured RPO and RTO.
- Recovery monitoring and alerting.
- Backup retention enforcement.

## 11. Automated isolated backup/restore test

CI runs `scripts/test-postgres-backup.ps1` using PowerShell 7 and an ephemeral pgvector PostgreSQL Compose project, with no published ports or hosted database credentials. It invokes the existing backup and recovery scripts against a synthetic fixture, checks SHA-256, verifies a restored row and vector independently, rejects a tampered archive, and checks temporary database and partial-file cleanup. The disposable container and fixture files are removed. No backup archives are uploaded to GitHub.

This test is not a production backup schedule, full application recovery drill or proof of production RPO/RTO. The outstanding tasks above remain open. Local backups may contain sensitive data: do not sync unencrypted database dumps to a cloud folder or commit them to version control.

## 12. Opt-in local backup job (2026-12-21)

`scripts/run-local-backup.ps1` is an explicit, scheduler-compatible PowerShell 7 entry point for the local Compose database. It requires a local Docker socket, running PostgreSQL service, explicit opt-in and an absolute backup directory outside the repository and known OneDrive folders. Choose a trusted, access-restricted encrypted local volume that is not synchronized or remotely mounted; the script cannot independently certify encryption or all possible mount/sync configurations. A per-directory exclusive lock prevents overlapping jobs using that directory. The job writes atomic JSON status evidence including checksum, archive size, timestamps and optional isolated restore duration. Thirty-day retention candidates are counted but never deleted automatically. Neither scheduling nor off-site storage is enabled automatically.

Example (choose an existing secure local drive and the actual Compose project):

```powershell
pwsh -NoProfile -File ./scripts/run-local-backup.ps1 -ConfirmLocalBackup -BackupDirectory D:\\SecureBackups\\AIPlatform -ComposeProject ai-engineering-cloud-platform -VerifyRestore
```

For scheduling, use Windows Task Scheduler with the same absolute script path and arguments, under the intended Docker-enabled account, after a successful manual run; use daily execution without `-VerifyRestore` and separate periodic isolated drills. Configure task failure notification, a maximum runtime and missed-run recovery explicitly. Inspect backup-status.json and archive freshness; the report records local activity, not production RPO/RTO. A failed or killed process can leave stale status or temporary files; monitoring must check timestamps and task exit codes. A directory lock coordinates only jobs sharing that directory, not arbitrary manual backup commands. CI exercises this path with synthetic data and checks opt-in, lock refusal, restore evidence and fixture integrity. No archives are uploaded to GitHub. Hosted backup, encrypted off-site storage, retention policy enforcement and production recovery remain outstanding.
