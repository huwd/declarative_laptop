"""Show how long the slow steps of recent CI builds took (issue #171).

Usage: ci-times.py [--limit N] [--branch NAME]

Reads the Build workflow's recent runs with the GitHub CLI, takes each run's
"Build system closure" job, and prints one row per job with the duration of
the job and of the steps that dominate it. GitHub keeps these timings with the
run, so nothing in CI has to record them. Runs still in progress are left out.

A step that didn't run shows as "-". "Import" is only non-zero when the
Actions cache held the slow packages; "Build" includes downloads from the
binary caches as well as local builds.
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime

WORKFLOW = "build.yml"
JOB_PREFIX = "Build system closure"

# Column heading, then the step's name in .github/workflows/build.yml.
STEPS = [
    ("Import", "Import cached packages"),
    ("Build", "Build NixOS closure"),
    ("Push", "Push cached packages to Cachix"),
    ("vulnix", "Run vulnix against closure"),
    ("grype", "Run grype against closure (advisory)"),
]


def parse_time(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def duration(item):
    """Seconds between an item's start and end, or None if it didn't run."""
    if item.get("conclusion") == "skipped":
        return None
    start, end = item.get("startedAt"), item.get("completedAt")
    if not start or not end:
        return None
    return int((parse_time(end) - parse_time(start)).total_seconds())


def fmt(seconds):
    if seconds is None:
        return "-"
    return f"{seconds // 60}:{seconds % 60:02d}"


def job_row(run, job):
    steps = {step["name"]: step for step in job.get("steps", [])}
    row = {
        "run": str(run["databaseId"]),
        "date": run["createdAt"][:16].replace("T", " "),
        "branch": run["headBranch"],
        "result": job.get("conclusion") or "-",
        "Job": fmt(duration(job)),
    }
    for heading, name in STEPS:
        step = steps.get(name)
        row[heading] = fmt(duration(step)) if step else "-"
    return row


def table(rows):
    columns = ["date", "branch", "result", "Job"] + [h for h, _ in STEPS] + ["run"]
    widths = {c: max([len(c)] + [len(r[c]) for r in rows]) for c in columns}
    lines = ["  ".join(c.ljust(widths[c]) for c in columns)]
    lines.append("  ".join("-" * widths[c] for c in columns))
    for row in rows:
        lines.append("  ".join(row[c].ljust(widths[c]) for c in columns))
    return "\n".join(line.rstrip() for line in lines)


def gh(*args):
    out = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return json.loads(out.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=20, help="runs to read (default 20)")
    parser.add_argument("--branch", help="only runs on this branch, such as main")
    args = parser.parse_args()

    query = ["run", "list", "--workflow", WORKFLOW, "--limit", str(args.limit),
             "--json", "databaseId,headBranch,createdAt,status"]
    if args.branch:
        query += ["--branch", args.branch]

    rows = []
    for run in gh(*query):
        if run["status"] != "completed":
            continue
        jobs = gh("run", "view", str(run["databaseId"]), "--json", "jobs")["jobs"]
        rows += [job_row(run, job) for job in jobs if job["name"].startswith(JOB_PREFIX)]

    if not rows:
        print("No completed build jobs found.")
        return 0
    print(table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
