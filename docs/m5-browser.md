# M5 integrated planner browser check

**PASS** on local Windows Chrome against the application at `c58f7dd` plus this test harness. Final run completed in 11.55 seconds with one passing test and three warnings. Timing includes setup and teardown. It is not a latency benchmark.

The opt-in [Python fixture](../backend/tests/m5_browser.py) starts the real API on loopback. The [browser script](../frontend/m5-browser.mjs) starts Vite and uses headless Chrome. The shared PostgreSQL fixture migrates and removes a random schema in `college_twin_test`. The fixture validates a clean 16-week edition, then deliberately doubles a classroom booking before inserting and freezing the test records directly. The normal loader rejects overlaps. A temporary link for IT/ECE F1 exists only for this test. Never copy it into a demo edition.

## Reproduce from the repository root in a fresh PowerShell session

Use the README backend test dependencies, frontend dependencies, installed Google Chrome and an existing dedicated local college_twin_test database. Leave loopback port 5187 free.

```powershell
npm.cmd install --prefix .tmp/m5-tools --ignore-scripts --no-audit --no-fund playwright-core@1.56.1
$env:NODE_PATH = (Resolve-Path .tmp/m5-tools/node_modules).Path
Set-Location backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe tests/m5_browser.py
```

## Expected behavior

1. Sign in as the fixture planner, search for F1 and choose the IT/ECE classroom.
2. Create a midnight snapshot on 5 January 2026. Verify a room overlap and the absence of the simulation action.
3. Keep the same campus selection. Create a clean midnight snapshot on 12 January. Verify that the selected campus room resolves to the exact fixture ID.
4. Close the room for its first hour of teaching. Inspect the three-stage comparison and verify one reassigned session.
5. Calculate a classroom forecast and then a weekly lab forecast. Verify insufficient history removes the earlier probability. These forecasts are independent of the closure.

## Viewer and narrow-screen extension

PASS in Chrome at 390 × 844. After the planner workflow, the check signs out and disables WebGL2 on reload. A viewer searches for a missing room, then selects F1 using Tab and Enter, changes floors and opens an unmapped room with Space. Page width is checked before logout, after room selection and on saved results.

The viewer opens the planner snapshot without creation controls. A forced network failure after the simulation loading message exercises the error path. Retrying restores the saved reassignment. ArrowRight scrolls the focused comparison table. Clearing cookies causes a real 401 on the next snapshot read and returns the user to sign-in with no visible comparison. Server-side expiry is covered separately by integration tests.

This is Chromium coverage. Physical room approval and presentation-machine acceptance remain open.

## Optional graphics rehearsal

Set `$env:M5_GRAPHICS = '1'` before the browser check on a WebGL2 machine. The check waits for the 3D labels, drags the campus in standard mode and then with Low graphics enabled, and completes the planner flow. Low graphics disables shadows and caps the pixel ratio at 1. Standard remains the default.

In local headless Chrome the median interval between successive mouse moves followed by animation-frame callbacks was 20.9 ms standard and 20.8 ms low. Maxima were 48.6 and 34.7 ms respectively. Each mode used 12 intervals after warmup. This small sample includes automation overhead and does not establish a speedup or measure GPU frame delivery. Rehearse on the actual presentation laptop.

## Silent backup walkthrough

Set `$env:M5_VIDEO = '1'` before running the browser check. Chrome captures six captioned views of the disposable planner workflow and checks that the WebM plays through before saving it to `.tmp/m5-walkthrough.webm`. Run from the repository root using the setup above. The file is a sequence of screenshots, excludes sign-in and contains synthetic data only. Copy the generated file to your presentation device for offline playback. Clear the option with `Remove-Item Env:M5_VIDEO` to return to the faster check.
