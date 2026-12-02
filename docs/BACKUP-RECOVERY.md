# Backup and recovery

The dashboard stays private. A public sW1TE catalog is not required. Individual creator invitations, payment links and delivery links still need a reachable backend when used remotely. Razorpay must be able to POST signed notifications to its HTTPS webhook endpoint. A hosted service address can provide this; buying a domain is optional.

From the repository folder, take an online snapshot into a new folder:

```powershell
.\.venv\Scripts\python.exe -m open_service_agents backup --out .local/backups/my-new-snapshot
```

The snapshot contains committed SQLite records, inline artwork, frozen approved product files and completed video contact sheets. It excludes runtime.env, email passwords, API keys and temporary reader caches. It still contains private customer and creator data. Keep it private. Hashes detect accidental corruption; they do not authenticate an untrusted backup.

Restore to a new isolated folder:

```powershell
.\.venv\Scripts\python.exe -m open_service_agents restore .local/backups/my-new-snapshot --out .local/recovery-check
```

An existing folder is never intentionally overwritten. Restore verifies checksums, SQLite integrity and the media inventory before exposing the destination. No services start and no credentials are imported. Check creator records and frozen downloads in isolation. Reconcile pending orders, uncertain provider requests and queued messages before switching a running service to a recovered copy. Do not run a second worker against the restored state with live credentials.

The operator-only `/v1/operations` endpoint reports failed/active task counts and configuration switches. It does not verify external reachability, merchant approval, delivery or settlement. The Home card shows payment mode and whether email sending is paused.
