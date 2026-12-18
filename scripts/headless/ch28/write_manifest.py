#!/usr/bin/env python3
"""Write runs/<run-id>/manifest.json: everything needed to reproduce or explain a run.

Called by run_batch.sh after analysis. Exits non-zero when a check fails (an
input hash does not match what Ghidra imported, a requested option override is
not the value Ghidra used, or builds disagree on the Ghidra/Java runtime).
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import shlex
import sys
from pathlib import Path

# Environment variables read by analyzeHeadless / launch.sh that change how Ghidra runs.
ENV_VARS = ["GHIDRA_HEADLESS_JAVA_OPTIONS", "GHIDRA_JAVA_OPTIONS", "GHIDRA_MAXMEM",
            "GHIDRA_HEADLESS_MAXMEM", "JAVA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"]

# Files of this project that take part in a run (all of ghidra_scripts/ is on -scriptPath).
SCRIPT_FILES = ["run_batch.sh", "compare.py", "write_manifest.py"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_nul_list(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [s for s in path.read_bytes().decode("utf-8").split("\0") if s]


def read_properties(path: Path) -> dict:
    props = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            props[k.strip()] = v.strip()
    return props


def normalize(s: str, root: Path, run_id: str) -> str:
    """Replace run-specific paths so command lines of different runs can be compared."""
    return s.replace(str(root), "<ROOT>").replace(run_id, "<RUN_ID>")


def one_value(values: dict, what: str, errors: list) -> object:
    """All builds should report the same runtime; return it or record a disagreement."""
    distinct = {json.dumps(v, sort_keys=True) for v in values.values()}
    if len(distinct) > 1:
        errors.append(f"builds disagree on {what}: {values}")
    return next(iter(values.values()), None)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--meta-dir", type=Path, required=True)
    ap.add_argument("--ghidra-home", type=Path, required=True)
    ap.add_argument("--bins", type=Path, required=True)
    ap.add_argument("--started", required=True)
    ap.add_argument("--exit-status", type=int, required=True)
    args = ap.parse_args()

    root, run_id, run_dir = args.root.resolve(), args.run_id, args.run_dir
    errors: list[str] = []

    argv = read_nul_list(args.meta_dir / "argv.bin")
    overrides = {}
    for item in read_nul_list(args.meta_dir / "options.bin"):
        name, value = item.split("=", 1)
        overrides[name.strip()] = value.strip()

    # Ghidra installation: application.properties plus what the JVM reported.
    gh_props_path = args.ghidra_home / "Ghidra" / "application.properties"
    gh_props = read_properties(gh_props_path)
    launch_props = args.ghidra_home / "support" / "launch.properties"

    # Inputs: every file headless imported (it imports bins/ recursively).
    inputs = []
    for p in sorted(x for x in args.bins.rglob("*") if x.is_file()):
        rel = p.relative_to(args.bins)
        inputs.append({"path": str(Path(args.bins.name) / rel), "build": rel.parts[0],
                       "size": p.stat().st_size, "sha256": sha256(p)})

    scripts = {}
    for name in SCRIPT_FILES:
        p = root / name
        if p.exists():
            scripts[name] = sha256(p)
    for p in sorted((root / "ghidra_scripts").iterdir()):
        if p.is_file():
            scripts[f"ghidra_scripts/{p.name}"] = sha256(p)

    # Per-build conditions written by ExportBuildJson.java.
    metas = {}
    for p in sorted(args.meta_dir.glob("*.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        metas[m["build"]] = m

    input_hash = {i["build"]: i["sha256"] for i in inputs}
    builds = {}
    for build in sorted(set(input_hash) | set(metas)):
        m = metas.get(build)
        if m is None:
            errors.append(f"{build}: no analysis conditions recorded (program not exported)")
            builds[build] = None
            continue
        if input_hash.get(build) != m["sha256"]:
            errors.append(f"{build}: imported SHA-256 {m['sha256']} != input {input_hash.get(build)}")
        opts = m["analysis_options"]
        applied = {}
        for name, want in overrides.items():
            got = opts.get(name, {}).get("value")
            ok = got is not None and got.lower() == want.lower()
            applied[name] = {"requested": want, "actual": got, "applied": ok}
            if not ok:
                errors.append(f"{build}: option '{name}' requested {want!r}, Ghidra used {got!r}")
        builds[build] = {
            "sha256": m["sha256"],
            "requested_overrides": applied,
            "non_default_options": {k: {"value": v["value"], "default": v["default"]}
                                    for k, v in opts.items() if not v["is_default"]},
            "analysis_options": opts,
        }

    ghidra_rt = one_value({b: m["ghidra"] for b, m in metas.items()}, "Ghidra runtime", errors)
    java_rt = one_value({b: m["java"] for b, m in metas.items()}, "Java runtime", errors)

    outputs = {}
    for p in sorted(run_dir.rglob("*")):
        if p.is_file() and p.name != "manifest.json" and "logs" not in p.relative_to(run_dir).parts:
            outputs[str(p.relative_to(run_dir))] = sha256(p)

    manifest = {
        "manifest_version": 1,
        "run_id": run_id,
        "started_at": args.started,
        "finished_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "exit_status": args.exit_status,
        "checks": {"ok": not errors, "errors": errors},
        "ghidra": {
            "home": str(args.ghidra_home),
            "version": gh_props.get("application.version"),
            "release_name": gh_props.get("application.release.name"),
            "build_date": gh_props.get("application.build.date"),
            "build_date_short": gh_props.get("application.build.date.short"),
            "revision": gh_props.get("application.revision.ghidra"),
            "runtime_reported": ghidra_rt,
            "application_properties_sha256": sha256(gh_props_path),
            "launch_properties_sha256": sha256(launch_props) if launch_props.exists() else None,
        },
        "java": java_rt,
        "command": {
            "argv": argv,
            "shell": shlex.join(argv),
            "argv_normalized": [normalize(a, root, run_id) for a in argv],
            "environment": {k: os.environ.get(k) for k in ENV_VARS},
            "environment_normalized": {k: (normalize(os.environ[k], root, run_id)
                                           if k in os.environ else None) for k in ENV_VARS},
        },
        "analysis_option_overrides": overrides,
        "inputs": inputs,
        "scripts": scripts,
        "outputs": outputs,
        "builds": builds,
    }

    out = run_dir / "manifest.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for e in errors:
        print(f"CHECK FAILED: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
