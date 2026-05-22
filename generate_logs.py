"""
Generate a realistic test log file with intentional edge cases.
Usage: python scripts/generate_logs.py [output_file] [num_lines]
"""

import random
import time
import json
import sys
from datetime import datetime, timezone, timedelta

PATHS = [
    "/api/users", "/api/users/12", "/api/login", "/api/logout",
    "/api/products", "/api/products/99", "/api/orders", "/api/health",
    "/static/app.js", "/static/style.css", "/favicon.ico",
]

METHODS = ["GET", "POST", "PUT", "DELETE", "PATCH"]

STATUS_CODES = [
    200, 200, 200, 200, 200,  # mostly 200s
    201, 204, 301, 302,
    400, 401, 403, 404, 404,
    500, 502, 503,
]

IPS = [
    "192.168.1.42", "10.0.0.7", "172.16.0.5",
    "203.0.113.10", "198.51.100.3", "192.0.2.15",
]

USER_AGENTS = [
    '"Mozilla/5.0 (Windows NT 10.0)"',
    '"curl/7.68.0"',
    '"python-requests/2.28.0"',
]


def iso_timestamp(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def slash_timestamp(dt):
    return dt.strftime("%Y/%m/%d %H:%M:%S")

def dash_timestamp(dt):
    return dt.strftime("%d-%b-%Y %H:%M:%S")

def unix_timestamp(dt):
    return str(int(dt.timestamp()))

def response_time_ms(ms):
    return f"{ms}ms"

def response_time_s(ms):
    return f"{ms/1000:.3f}s"

def response_time_bare(ms):
    return str(ms)


def make_normal_line(dt):
    ip = random.choice(IPS)
    method = random.choice(METHODS)
    path = random.choice(PATHS)
    status = random.choice(STATUS_CODES)
    ms = random.randint(10, 3000)

    ts_fn = random.choice([iso_timestamp, slash_timestamp, dash_timestamp, unix_timestamp])
    rt_fn = random.choice([response_time_ms, response_time_s, response_time_bare])

    line = f"{ts_fn(dt)} {ip} {method} {path} {status} {rt_fn(ms)}"

    # ~15% chance of extra fields
    if random.random() < 0.15:
        line += f" {random.choice(USER_AGENTS)}"

    # ~5% chance of missing status code
    if random.random() < 0.05:
        line = f"{ts_fn(dt)} {ip} {method} {path} - {rt_fn(ms)}"

    return line


def make_json_line(dt):
    return json.dumps({
        "timestamp": iso_timestamp(dt),
        "ip": random.choice(IPS),
        "method": random.choice(METHODS),
        "path": random.choice(PATHS),
        "status": random.choice(STATUS_CODES),
        "response_ms": random.randint(10, 3000),
    })


def make_malformed_line():
    choices = [
        "",  # blank line
        "WARN  JVM heap usage at 87%",
        "java.lang.NullPointerException",
        "    at com.example.App.handle(App.java:42)",
        "partial log entr",
        "---",
        "2024-03-15T14:23:01Z",  # timestamp only
        "GET /api/users 200",  # missing fields
    ]
    return random.choice(choices)


def generate(output_file, num_lines=2000):
    start_dt = datetime(2024, 3, 15, 10, 0, 0, tzinfo=timezone.utc)

    with open(output_file, "w") as f:
        for i in range(num_lines):
            dt = start_dt + timedelta(seconds=i * random.uniform(0.5, 3))
            r = random.random()

            if r < 0.05:
                line = make_malformed_line()
            elif r < 0.12:
                line = make_json_line(dt)
            else:
                line = make_normal_line(dt)

            f.write(line + "\n")

    print(f"Generated {num_lines} lines → {output_file}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "sample.log"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    generate(out, n)
