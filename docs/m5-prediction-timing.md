# M5 prediction timing

Application revision `3733129`, default seed 42, 16 weeks, 240 synthetic students. [Raw timings and input fingerprints](m5-prediction-timing.json) include the cutoff and model checksum.

| Response | Warm median | Warm p95 |
| --- | ---: | ---: |
| Eligible classroom | 17.68 ms | 20.77 ms |
| Insufficient lab history | 14.67 ms | 18.05 ms |

A signed-in viewer queried each student's first offering of each type in API order. The first request per type is reported separately, followed by 20 sequential requests for different students. The p95 is the 19th sorted warm sample. Each response was checked for source, model, student, offering, expected status and presence or absence of a score. Timings include local FastAPI TestClient, PostgreSQL and JSON decoding. They exclude student and offering lookup, network latency, browser rendering and concurrent load. First calls do not represent cold startup.

Run from the repository root with the backend test environment and college_twin_test available. The script uses a disposable schema and replaces the JSON report on success.

```powershell
Set-Location backend
$env:PYTHONPATH = (Get-Location).Path
..\.venv\Scripts\python.exe tests/m5_prediction_timing.py
```
