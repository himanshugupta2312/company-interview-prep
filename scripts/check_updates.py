"""Record new upstream versions so that a commit (and therefore a redeploy) happens.

Run from the repository root:  python -m scripts.check_updates

Fetches the upstream repositories and compares their commits with the ones in
source-versions.json. When they differ, the new data is parsed first; the file is
only rewritten if the question counts still look healthy. Vercel fetches the
upstream data at build time, so committing that file publishes the new questions.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import app
from scripts.fetch_sources import SOURCES, SOURCES_DIRECTORY, fetch_source, run_git

VERSIONS_FILE = Path(__file__).resolve().parents[1] / "source-versions.json"
# A bigger drop than this means upstream probably broke or moved its files.
MINIMUM_SHARE_OF_PREVIOUS = 0.9


def shrunk(previous: dict[str, int], current: dict[str, int]) -> list[str]:
    """Names of the counts that are empty or fell too far."""
    return [
        name for name, count in current.items()
        if count == 0 or count < previous.get(name, 0) * MINIMUM_SHARE_OF_PREVIOUS
    ]


def main() -> int:
    versions = {}
    for source in SOURCES:
        fetch_source(source)
        head = run_git("rev-parse", "HEAD", cwd=SOURCES_DIRECTORY / source.name, capture_output=True)
        versions[source.name] = head.stdout.strip()

    recorded = json.loads(VERSIONS_FILE.read_text(encoding="utf-8")) if VERSIONS_FILE.exists() else {}
    if recorded.get("versions") == versions:
        print("No upstream changes.")
        return 0

    questions, companies = app._read_leetcode_questions()
    counts = {
        "companies": len(companies),
        "coding_questions": len(questions),
        "system_design_questions": len(app._read_system_design_questions()),
    }
    print(f"Upstream changed. New counts: {counts}")
    problems = shrunk(recorded.get("counts", {}), counts)
    if problems:
        print(
            f"Not publishing: {', '.join(problems)} dropped sharply from {recorded.get('counts')}.",
            file=sys.stderr,
        )
        return 1

    VERSIONS_FILE.write_text(
        json.dumps({"versions": versions, "counts": counts}, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
