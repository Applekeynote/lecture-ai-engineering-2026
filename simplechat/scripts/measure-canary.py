"""Measure a course Lambda alias using synthetic prompts only.

Run in the assigned student AWS session after reviewing and applying its plan.
The CSV contains version, outcome, timings and stop reason. No payload text or IDs.
"""

import argparse
import base64
import csv
import json
import re
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter, sleep

FIELDS = ("attempt", "version", "status", "duration_ms", "init_ms", "client_ms", "stop_reason")
EVENT = {"body": json.dumps({
    "message": "Explain the difference between authentication and authorization in three short sentences.",
    "conversationHistory": [],
})}


def measure(function, region, attempt, event_file, response_file):
    started = perf_counter()
    proc = subprocess.run(
        ["aws", "lambda", "invoke", "--function-name", function, "--qualifier", "live",
         "--region", region, "--log-type", "Tail", "--cli-binary-format", "raw-in-base64-out",
         "--payload", f"file://{event_file}", "--no-cli-pager", "--output", "json", str(response_file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=45,
    )
    client_ms = round((perf_counter() - started) * 1000, 1)
    row = {"attempt": attempt, "status": "invoke_error", "client_ms": client_ms}
    if proc.returncode:
        return row

    metadata = json.loads(proc.stdout)
    row["version"] = metadata.get("ExecutedVersion")
    if metadata.get("FunctionError"):
        row["status"] = "function_error"
    else:
        envelope = json.loads(response_file.read_text(encoding="utf-8"))
        row["status"] = envelope.get("statusCode") or "missing_status"

    log = base64.b64decode(metadata.get("LogResult") or "").decode("utf-8", errors="replace")
    for field, pattern in [
        ("duration_ms", r"\bREPORT\b[^\n]*?\bDuration:\s*([\d.]+) ms"),
        ("init_ms", r"\bInit Duration:\s*([\d.]+) ms"),
        ("stop_reason", r'"stopReason":\s*"([a-z_]+)"'),
    ]:
        match = re.search(pattern, log)
        if match:
            row[field] = match.group(1)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--function", default="simplechat-chat")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--count", type=int, default=30, choices=range(1, 61), metavar="1–60")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="aie7-canary-") as directory:
        event_file = Path(directory) / "event.json"
        response_file = Path(directory) / "response.json"
        event_file.write_text(json.dumps(EVENT), encoding="utf-8")
        with args.output.open("x", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=FIELDS)
            writer.writeheader()
            for attempt in range(1, args.count + 1):
                try:
                    row = measure(args.function, args.region, attempt, event_file, response_file)
                except subprocess.TimeoutExpired:
                    row = {"attempt": attempt, "status": "cli_timeout"}
                writer.writerow(row)
                output.flush()
                print(attempt, row.get("version", "-"), row["status"], flush=True)
                if attempt < args.count:
                    sleep(1)


if __name__ == "__main__":
    main()

