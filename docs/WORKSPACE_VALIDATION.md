# Workspace validation and local backup automation

## Dashboard contract
The twenty registered navigation IDs have a lightweight source-level regression test in frontend/tests/workspaceNavigation.test.mjs. CI runs all Node test files and the existing Next.js production build. These checks do not replace browser interaction testing or authenticated API end-to-end testing.

The mobile navigation is collapsible, closes on selecting a workspace, exposes its expanded state and current page to assistive technology, and preserves the desktop navigation. Keyboard focus and reduced-motion preferences are supported.

## Local PostgreSQL backup

From the repository root, with the local Docker Compose PostgreSQL service running:

```powershell
powershell -NoProfile -File scripts/backup-postgres.ps1
```

The script generates a unique custom-format archive, verifies its archive listing, copies it to the ignored local backups directory, and writes a SHA-256 sidecar. It checks native command exit codes and cleans up temporary files. No credentials are embedded, no live database is overwritten, and no existing backup is automatically deleted.

Backups contain sensitive data. Use a protected workstation and restrict directory access. This script does not encrypt, upload, schedule, or verify a full restoration. Use the isolated recovery drill documented in DISASTER_RECOVERY.md to test restoration. Production scheduling, off-site encryption, retention and measured RPO/RTO remain open.

## AI quality configuration

Quality gate and regression thresholds reject Boolean, non-numeric, non-finite, and out-of-range values. Parameterized tests cover invalid inputs. This is configuration hardening, not new model evaluation or production promotion enforcement.

## Restore verification

Run locally against the Compose database service:

```powershell
powershell -NoProfile -File scripts/verify-postgres-restore.ps1 -BackupPath backups/<archive>.dump
```

The restore helper verifies the sidecar checksum, validates the archive, restores without owner/ACL changes into a unique isolated database, checks public table count, reports elapsed duration and drops only the database it successfully created. It does not verify all data, encrypt archives, or test hosted recovery. Run on a trusted local backup only. Execution is not yet verified on the workstation.

## Observability and LLMOps

Health probes collect up to 60 samples per endpoint, prevent overlapping runs, pause automatic polling in hidden tabs and report nearest-rank P95, mean, failures and HTTP status. These are browser round-trip measurements. Recorded GPU concurrency results expose speedup and scaling efficiency relative to concurrency one, not live GPU utilization.
