# Log Analyzer

A command-line tool that parses web server log files and prints a clear summary report.

## Quick Start (Fresh Machine)

```bash
# 1. Clone / download the repo
# 2. No external dependencies — uses Python standard library only

# Generate a test log file
python scripts/generate_logs.py sample.log 2000

# Run the analyzer
python analyze.py sample.log
```

Python 3.7+ is required. No pip installs needed.

---

## What It Outputs

```
════════════════════════════════════════════════════════════
        LOG ANALYZER — SUMMARY REPORT
════════════════════════════════════════════════════════════
  Total lines read   : 2,000
  Parsed successfully: 1,873
  Malformed / skipped:    87
  JSON-format lines  :    40

── STATUS CODE BREAKDOWN ────────────────────────────────────
  200       941  ██████████████████████████████
  404       210  ██████
  500        88  ██
  ...

── TOP 10 SLOWEST ENDPOINTS (avg response time) ─────────────
  2341.2 ms   /api/orders
  ...

── HIGH ERROR RATE ENDPOINTS (>20% errors) ──────────────────
  43.5%  (89/204)   /api/login
  ...

⚠  5XX SERVER ERRORS BY ENDPOINT
     88  /api/products
  ...
```

---

## Log Generator

```bash
# Default: 2000 lines → sample.log
python scripts/generate_logs.py

# Custom output file and line count
python scripts/generate_logs.py my_test.log 50000
```

The generator produces a realistic mix:
- Multiple timestamp formats (ISO 8601, `2024/03/15`, `15-Mar-2024`, Unix epoch)
- Response times in `ms`, `s`, and bare numbers
- Missing status codes (`-`)
- Extra fields like user-agent strings
- JSON-formatted lines
- Malformed lines (blank lines, stack traces, partial writes)

---

## Handled Edge Cases

| Edge Case | Behavior |
|---|---|
| Blank lines | Silently skipped, not counted as malformed |
| JSON log lines | Parsed separately, counted in summary |
| Different timestamp formats | Tried in order; line parsed if any matches |
| Response time in seconds | Converted to ms automatically |
| Missing status code (`-`) | Recorded as `"-"`, excluded from error rate calc |
| Extra trailing fields | Regex ignores them cleanly |
| Completely malformed lines | Counted and reported, never crash |
| UTF-8 errors | File opened with `errors="replace"` |

---

## Project Structure

```
log_analyzer/
├── analyze.py              # Main tool
├── scripts/
│   └── generate_logs.py    # Test data generator
├── README.md
└── ANSWERS.md
```
