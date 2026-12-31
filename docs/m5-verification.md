# M5 local acceptance record

Tested code revision [731401d](https://github.com/vishnu2006034/College-twin/commit/731401d0f0abeb9991af14f9e54ace8ad9ddb5ec) on Windows. No production deployment or remote CI result is implied.

| Final rerun | Result |
| --- | --- |
| `python scripts/test_local_postgres.py` using the project interpreter | PASS, 173 passed, 0 skipped, 24 warnings in 46.32 s |
| Frontend `npm.cmd test` | PASS, 47 tests in 7 files |
| Frontend `npm.cmd run build` | PASS, lazy CampusScene chunk 946.35 kB minified, 256.52 kB gzip. Vite size warning remains. |
| Ruff on backend app, tests, migrations and startup verifier | PASS |
| [Chrome integration](m5-browser.md) | PASS, 1 passed with 3 warnings in 16.30 s |

The backend suite covers origin checks, missing CSRF, planner/viewer access, expired database sessions, invalid requests and edition isolation. The frontend rejects changed model provenance. The browser check covers the planner workflow, viewer retrieval, interrupted requests, narrow keyboard navigation and lost cookies. Dependency and pytest warnings remain.

## Rehearsal assets and limits

- [Prediction timing](m5-prediction-timing.md) used the full seed-42 edition. The [restore rehearsal](m5-restore.md) verified a logical copy and startup against the same content hash and model.
- [Browser and video instructions](m5-browser.md) use a separate 16-week, two-student-per-section fixture with an intentional double booking and a temporary F1 binding. The pinned clean edition will not reproduce that conflict. Use a separately reviewed conflict fixture if the presentation needs one. Never imply a closure resolved the original overlap.
- The six-view silent WebM passed playback in Chrome and all six scenes were inspected. The recording is generated locally. Sign-in screens are excluded.
- Low graphics and standard modes passed the local interaction check. Confirm acceptable responsiveness on presentation hardware.

## Team acceptance still open

Record the approved physical space ID, synthetic room ID, edition and review note for each demo link. Verify the selected room and snapshot share the same edition. A second teammate should independently demonstrate the conflict guard, switch to a clean midnight snapshot, compare reassignment results, review both forecast states and reopen the saved results as a viewer. Record the machine, revision, edition, reviewer and outcome before closing Gate E.
