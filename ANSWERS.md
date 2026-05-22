# ANSWERS.md

## 1. How to Run

Requirements: Python 3.7+ (no external packages needed).

```bash
# Step 1 — Generate a test log file
python scripts/generate_logs.py sample.log 2000

# Step 2 — Analyze it
python analyze.py sample.log

# Or point it at any log file
python analyze.py /var/log/myapp/access.log
```

---

## 2. Stack Choice

**Python (standard library only)** — no pip installs, no virtual environment setup.

Reasons:
- `re`, `json`, `collections`, `datetime` cover everything needed with zero dependencies.
- Anyone evaluating the submission can run it immediately on any machine that has Python 3.7+.
- Python's regex engine handles the multi-format timestamp matching cleanly.

**A worse choice would be:** a Node.js or Go solution with a dependency tree. Even if the tool itself is well-written, requiring `npm install` or `go mod download` adds friction and failure modes (network access, version conflicts) that have nothing to do with the actual problem being solved.

---

## 3. One Real Edge Case

**Blank lines → silent skip, not counted as malformed.**

File: `analyze.py`, line 76 (inside `parse_line`):

```python
if not line:          # ← blank-line edge case (line 76)
    return None
```

Without this check, a blank line still returns `None` from `parse_line`, but then the caller (in `main`) would count it as malformed:

```python
if result is None:
    if line.strip():   # only count non-blank lines as malformed
        malformed += 1
```

Both guards are needed together. The inner `if line.strip()` in `main` ensures blank lines don't inflate the malformed counter, giving users an honest count of *genuinely* bad lines rather than noise from normal log file whitespace.

---

## 4. AI Usage

**Tool used:** Claude (claude.ai)

**What I asked:** "Give me a Python regex that handles these four timestamp formats in one pass: ISO 8601, `2024/03/15 14:23:01`, `15-Mar-2024 14:23:01`, and Unix epoch."

**What it gave me:** A single large alternation regex with named groups trying to match all four in one pattern.

**What I changed and why:** I replaced the single-regex approach with a list of `(pattern, format_string)` pairs tried in order (`TS_PATTERNS` in `analyze.py`, lines 14–21). The single alternation was hard to read and debug — when a new format appeared, it was unclear which branch matched. The list approach makes each format explicit, easy to extend, and simple to test in isolation.

---

## 5. Honest Gap

**The response-time percentile stats are missing.**

The report shows *average* response time per endpoint, but averages hide tail latency. An endpoint averaging 200 ms could have a p99 of 4000 ms — exactly the kind of thing that matters on call.

**What I'd do with another day:** Add a `percentiles(values, [50, 95, 99])` function and display a p50 / p95 / p99 table per endpoint instead of just the mean. Python's `statistics.quantiles` (3.8+) makes this straightforward.
