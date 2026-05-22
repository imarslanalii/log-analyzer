"""
Log Analyzer — parses web server logs and prints a summary report.
Usage: python analyze.py <logfile>
"""

import re
import sys
import json
from collections import defaultdict
from datetime import datetime


# ── Regex patterns for different timestamp formats ──────────────────────────
TS_PATTERNS = [
    # ISO 8601: 2024-03-15T14:23:01Z
    (re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?)"), "%Y-%m-%dT%H:%M:%SZ"),
    # Slash: 2024/03/15 14:23:01
    (re.compile(r"(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})"), "%Y/%m/%d %H:%M:%S"),
    # Dash-month: 15-Mar-2024 14:23:01
    (re.compile(r"(\d{2}-[A-Za-z]{3}-\d{4} \d{2}:\d{2}:\d{2})"), "%d-%b-%Y %H:%M:%S"),
    # Unix epoch: 1710512581
    (re.compile(r"^(\d{10})\b"), "epoch"),
]

# Main log line pattern (after timestamp is stripped)
LINE_RE = re.compile(
    r"([\d\.]+)\s+"           # IP address
    r"(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+"  # HTTP method
    r"(\S+)\s+"               # path
    r"(-|\d{3})\s+"           # status code or "-"
    r"(\d+(?:\.\d+)?)(ms|s)?" # response time + optional unit
)

# Response time normalizer
def to_ms(value: str, unit: str) -> float:
    """Convert response time to milliseconds."""
    v = float(value)
    if unit == "s":
        return v * 1000
    return v  # ms or bare number treated as ms


def parse_timestamp(raw_line: str):
    """Try each timestamp pattern; return (datetime_or_None, remaining_text)."""
    for pattern, fmt in TS_PATTERNS:
        m = pattern.search(raw_line)
        if m:
            ts_str = m.group(1)
            rest = raw_line[m.end():].strip()
            try:
                if fmt == "epoch":
                    dt = datetime.fromtimestamp(int(ts_str), tz=None).replace(tzinfo=None)
                else:
                    ts_str = ts_str.rstrip("Z")
                    fmt_clean = fmt.rstrip("Z")
                    dt = datetime.strptime(ts_str, fmt_clean)
                return dt, rest
            except ValueError:
                continue
    return None, raw_line


def try_parse_json(line: str):
    """Try to parse a JSON-formatted log line."""
    try:
        obj = json.loads(line)
        ts = None
        for key in ("timestamp", "time", "ts", "@timestamp"):
            if key in obj:
                for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S"):
                    try:
                        ts = datetime.strptime(str(obj[key]).rstrip("Z"), fmt.rstrip("Z"))
                        break
                    except ValueError:
                        pass
                break

        method = obj.get("method", "")
        path = obj.get("path", obj.get("url", ""))
        status = str(obj.get("status", obj.get("status_code", "-")))
        resp_ms = obj.get("response_ms", obj.get("duration_ms", obj.get("latency", None)))

        if method and path:
            return {
                "timestamp": ts,
                "ip": obj.get("ip", obj.get("remote_addr", "unknown")),
                "method": method,
                "path": path,
                "status": status if status.isdigit() else "-",
                "response_ms": float(resp_ms) if resp_ms is not None else None,
                "source": "json",
            }
    except (json.JSONDecodeError, TypeError):
        pass
    return None


def parse_line(line: str):
    """
    Parse one log line. Returns a dict on success, or None if malformed.
    Edge case handled (line 76): lines that are blank or pure whitespace
    are immediately skipped here — without this check the regex would
    run against an empty string and produce a confusing 'malformed' count.
    """
    line = line.strip()
    if not line:          # ← blank-line edge case (line 76)
        return None

    # Try JSON first
    json_result = try_parse_json(line)
    if json_result:
        return json_result

    # Try standard / alternate timestamp formats
    dt, rest = parse_timestamp(line)

    m = LINE_RE.search(rest)
    if not m:
        return None  # genuinely malformed

    ip, method, path, status, resp_val, resp_unit = m.groups()
    resp_ms = to_ms(resp_val, resp_unit or "ms")

    return {
        "timestamp": dt,
        "ip": ip,
        "method": method,
        "path": path,
        "status": status,
        "response_ms": resp_ms,
        "source": "text",
    }


# ── Analysis ─────────────────────────────────────────────────────────────────

def analyze(records):
    total = len(records)

    status_counts = defaultdict(int)
    path_times = defaultdict(list)      # path → [response_ms]
    path_counts = defaultdict(int)
    path_errors = defaultdict(int)      # path → 4xx/5xx count
    ip_counts = defaultdict(int)
    method_counts = defaultdict(int)
    error_5xx = defaultdict(int)        # path → 5xx count

    for r in records:
        status_counts[r["status"]] += 1
        path_counts[r["path"]] += 1
        method_counts[r["method"]] += 1
        ip_counts[r["ip"]] += 1

        if r["response_ms"] is not None:
            path_times[r["path"]].append(r["response_ms"])

        if r["status"] != "-":
            code = int(r["status"])
            if code >= 400:
                path_errors[r["path"]] += 1
            if code >= 500:
                error_5xx[r["path"]] += 1

    return {
        "total": total,
        "status_counts": dict(sorted(status_counts.items())),
        "path_times": path_times,
        "path_counts": dict(path_counts),
        "path_errors": dict(path_errors),
        "ip_counts": dict(ip_counts),
        "method_counts": dict(method_counts),
        "error_5xx": dict(error_5xx),
    }


# ── Report ────────────────────────────────────────────────────────────────────

def hr(char="─", width=60):
    print(char * width)

def section(title):
    print()
    hr()
    print(f"  {title}")
    hr()

def print_report(stats, total_lines, malformed_count, json_count):
    total = stats["total"]

    print()
    print("=" * 60)
    print("        LOG ANALYZER — SUMMARY REPORT")
    print("=" * 60)
    print(f"  Total lines read   : {total_lines:,}")
    print(f"  Parsed successfully: {total:,}")
    print(f"  Malformed / skipped: {malformed_count:,}")
    print(f"  JSON-format lines  : {json_count:,}")

    # ── Status code breakdown ─────────────────────────────────────
    section("STATUS CODE BREAKDOWN")
    for code, count in sorted(stats["status_counts"].items()):
        bar = "█" * min(30, count // max(1, total // 30))
        label = f"  {code:<6} {count:>6}  {bar}"
        print(label)

    # ── Top 10 slowest endpoints ──────────────────────────────────
    section("TOP 10 SLOWEST ENDPOINTS (avg response time)")
    avg_times = {
        path: sum(times) / len(times)
        for path, times in stats["path_times"].items()
        if times
    }
    slowest = sorted(avg_times.items(), key=lambda x: x[1], reverse=True)[:10]
    for path, avg in slowest:
        print(f"  {avg:>8.1f} ms   {path}")

    # ── Top 10 most requested paths ───────────────────────────────
    section("TOP 10 MOST REQUESTED PATHS")
    top_paths = sorted(stats["path_counts"].items(), key=lambda x: x[1], reverse=True)[:10]
    for path, count in top_paths:
        error_count = stats["path_errors"].get(path, 0)
        error_pct = (error_count / count * 100) if count else 0
        print(f"  {count:>6}  {error_pct:>5.1f}% errors   {path}")

    # ── Error-prone endpoints (>20% error rate) ───────────────────
    section("HIGH ERROR RATE ENDPOINTS (>20% errors)")
    found_any = False
    for path, count in stats["path_counts"].items():
        errors = stats["path_errors"].get(path, 0)
        rate = errors / count * 100 if count else 0
        if rate > 20 and count >= 5:
            print(f"  {rate:>5.1f}%  ({errors}/{count})   {path}")
            found_any = True
    if not found_any:
        print("  None found.")

    # ── Top IPs ──────────────────────────────────────────────────
    section("TOP 10 IP ADDRESSES BY REQUEST COUNT")
    top_ips = sorted(stats["ip_counts"].items(), key=lambda x: x[1], reverse=True)[:10]
    for ip, count in top_ips:
        print(f"  {count:>6}   {ip}")

    # ── HTTP methods ─────────────────────────────────────────────
    section("HTTP METHOD BREAKDOWN")
    for method, count in sorted(stats["method_counts"].items(), key=lambda x: x[1], reverse=True):
        print(f"  {method:<8} {count:>6}")

    # ── 5xx alert ────────────────────────────────────────────────
    if stats["error_5xx"]:
        section("⚠  5XX SERVER ERRORS BY ENDPOINT")
        for path, count in sorted(stats["error_5xx"].items(), key=lambda x: x[1], reverse=True):
            print(f"  {count:>5}  {path}")

    print()
    hr("=")
    print()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze.py <logfile>")
        sys.exit(1)

    logfile = sys.argv[1]

    try:
        with open(logfile, "r", errors="replace") as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Error: file not found: {logfile}")
        sys.exit(1)

    records = []
    malformed = 0
    json_count = 0

    for line in lines:
        result = parse_line(line)
        if result is None:
            if line.strip():   # only count non-blank lines as malformed
                malformed += 1
        else:
            if result["source"] == "json":
                json_count += 1
            records.append(result)

    if not records:
        print("No valid log lines found.")
        sys.exit(0)

    stats = analyze(records)
    print_report(stats, len(lines), malformed, json_count)


if __name__ == "__main__":
    main()
