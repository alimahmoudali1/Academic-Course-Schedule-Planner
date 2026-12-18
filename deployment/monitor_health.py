"""NFR-04 evidence: check GET /health every 60 s and append the result to a CSV.

Each line is  timestamp,status,latency_ms
    timestamp   local time, ISO 8601 with the UTC offset
    status      the HTTP status (200 = up, 503 = database down), or "error" if
                the server did not answer at all (counted as down)
    latency_ms  time until the answer, in milliseconds

Usage (from the repository root; standard library only):
    python deployment/monitor_health.py                       # http://127.0.0.1:5000/health
    python deployment/monitor_health.py --url http://localhost:8000/health
    python deployment/monitor_health.py --summary             # uptime % of the CSV so far
Stop it with Ctrl+C.
"""
import argparse
import csv
import os
import time
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_URL = "http://127.0.0.1:5000/health"
DEFAULT_OUT = os.path.join("docs", "testing", "nfr04_health.csv")
HEADER = ["timestamp", "status", "latency_ms"]


def check_once(url, timeout=10):
    """(status, latency_ms) for one request to the health URL."""
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            status = response.status
    except urllib.error.HTTPError as error:  # e.g. 503 from /health
        status = error.code
    except (urllib.error.URLError, OSError):  # refused, timed out, no network
        status = "error"
    return status, round((time.perf_counter() - start) * 1000, 1)


def append_row(path, status, latency_ms):
    """Append one result; write the header first if the file is new."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(HEADER)
        writer.writerow([datetime.now().astimezone().isoformat(timespec="seconds"), status, latency_ms])


def find_gaps(timestamps, interval=60):
    """Monitoring gaps: places where two checks are more than 2 intervals apart
    (e.g. the laptop was asleep). Returns (count, missing seconds beyond the normal interval)."""
    count, missing = 0, 0.0
    for before, after in zip(timestamps, timestamps[1:]):
        delta = (after - before).total_seconds()
        if delta > 2 * interval:
            count += 1
            missing += delta - interval
    return count, missing


def _duration(seconds):
    hours, rest = divmod(int(round(seconds)), 3600)
    return f"{hours} h {rest // 60} min"


def summarize(path, interval=60):
    """Uptime % (share of checks that answered 200), time covered, gaps and mean latency."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return "No checks yet."
    up = [r for r in rows if r["status"] == "200"]
    mean = sum(float(r["latency_ms"]) for r in up) / len(up) if up else 0.0
    times = [datetime.fromisoformat(r["timestamp"]) for r in rows]
    covered = (times[-1] - times[0]).total_seconds()
    expected = int(covered // interval) + 1
    gaps, missing = find_gaps(times, interval)
    return (
        f"Checks: {len(rows)} from {rows[0]['timestamp']} to {rows[-1]['timestamp']} "
        f"({_duration(covered)}; expected about {expected} at one per {interval:g} s)\n"
        f"Up (200): {len(up)}  Down: {len(rows) - len(up)}  "
        f"Uptime: {100 * len(up) / len(rows):.2f}% of the checks that ran\n"
        f"Gaps (no check for over {2 * interval:g} s): {gaps}, missing time {_duration(missing)}\n"
        f"Mean latency when up: {mean:.1f} ms"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--interval", type=float, default=60, help="seconds between checks (default 60)")
    parser.add_argument("--count", type=int, default=0, help="stop after this many checks (0 = run until Ctrl+C)")
    parser.add_argument("--summary", action="store_true", help="print the uptime summary of --out and exit")
    args = parser.parse_args()

    if args.summary:
        print(summarize(args.out, args.interval))
        return

    print(f"Checking {args.url} every {args.interval:g} s -> {args.out} (Ctrl+C to stop)")
    done = 0
    try:
        while True:
            status, latency_ms = check_once(args.url)
            append_row(args.out, status, latency_ms)
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {status}  {latency_ms} ms", flush=True)
            done += 1
            if args.count and done >= args.count:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
