# M5 synthetic edition recovery

[Candidate edition and model](m5-demo.json) use seed 42, 16 weeks and 30 students per section, starting 5 January 2026. Use 30 March at midnight IST for the forecast. This clean edition contains no deliberately injected overlap or approved campus links. The separate [browser fixture](m5-browser.md) demonstrates a deliberate conflict on disposable records only.

From the repository root with the documented local dependencies and dedicated college_twin_test database, run the following.

```powershell
.\.venv\Scripts\python.exe scripts/verify_m1_startup.py --restore-demo
```

[Rehearsal result](m5-restore.json) covers a logical round trip of generated operational rows. A random source schema is migrated and seeded. The script keeps the generated edition metadata and reads all domain tables into memory with timestamps in UTC, then removes the source. A second migrated schema validates the rows against the pinned hash and imports them through the normal loader. Reimport must be idempotent.

The launcher starts the real frontend and backend. Both roles verify the restored edition, model checksum, room inventory, CSRF enforcement and logout. Cleanup stops owned services and removes the test schema. This rehearsal excludes user accounts, saved runs, mappings and recovery of a live database from disk. It never targets the actual demo database.
