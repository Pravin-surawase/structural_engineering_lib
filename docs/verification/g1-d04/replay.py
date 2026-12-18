"""Run the D04 exercise in a new output folder, without checkout imports."""

import argparse
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def execute(*args, capture=False):
    return subprocess.run(
        [sys.executable, "-I", "-B", *args],
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="New directory. Defaults to a temporary folder."
    )
    args = parser.parse_args()
    if not sys.flags.isolated or sys.prefix == sys.base_prefix:
        parser.error("Use a fresh virtual environment and python -I -B replay.py")
    api = runpy.run_path(str(ROOT / "use_wheel.py"))
    source = api["binding"]()
    execute("-m", "pip", "check")
    status = json.loads(
        execute("-m", "structural_lib", "install-preflight", "--json", capture=True)
    )
    identity = status["runtime_identity"]
    if not (
        identity["execution_mode"] == "INSTALLED_DISTRIBUTION"
        and identity["metadata_matches_runtime"]
        and identity["package_version"] == "0.33.0"
        and status["qualified_review_required"]
    ):
        raise ValueError("Require installed 0.33.0 and retained review boundary")
    execute("-S", "independent.py")
    if args.output is None:
        dest = Path(tempfile.mkdtemp(prefix="d04-replay-"))
    else:
        dest = args.output.resolve()
        dest.mkdir(parents=True, exist_ok=False)
    print(
        f"Verified {source['package_files']} installed files. Replay directory {dest}",
        flush=True,
    )
    (dest / "preflight.json").write_text(json.dumps(status, indent=2) + "\n")
    for action in ("preview", "review"):
        execute(
            "-m",
            "structural_lib",
            "floor-review",
            action,
            api["PACKET"],
            "--profile",
            "etabs-paired",
            "-o",
            dest / (action + ".json"),
        )
    read = api["read"]
    preview = read(dest / "preview.json")
    if preview["intake_status"] != "ACCEPTED" or preview["summary"][
        "engineering_statuses"
    ] != {"NOT_EVALUATED": 3}:
        raise ValueError("Changed preview")
    execute("use_wheel.py", dest)
    review = read(dest / "review.json")
    if review["intake_status"] != "ACCEPTED" or review != read(dest / "floor.json"):
        raise ValueError("CLI review and Python API differ")
    execute("-S", "compare.py", dest)
    print(
        "CLI and API agree. See summary.json, differences.json and observations.json."
    )


if __name__ == "__main__":
    main()
