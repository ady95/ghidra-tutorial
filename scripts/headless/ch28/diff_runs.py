#!/usr/bin/env python3
"""Summarize the differences between two run folders made by run_batch.sh.

Compares manifest.json (Ghidra/Java, command line, inputs, scripts, analysis
options) and the per-build result JSON (counts, main, functions and their
signatures). Run-specific paths are normalized, so two runs with the same
conditions show no command-line difference.

Usage: ./diff_runs.py runs/<run-a> runs/<run-b> [--max-examples N] [--output diff.md]
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

FUNC_FIELDS = ["name", "size", "thunk", "thunk_target", "library", "signature",
               "signature_source", "calling_convention", "return_type", "return_storage",
               "parameters", "varargs", "no_return", "custom_storage"]
TOP_FIELDS = ["file_name", "sha256", "executable_format", "language_id",
              "compiler_spec_id", "image_base"]


def load_run(path: Path) -> tuple[dict, dict]:
    mf = path / "manifest.json"
    if not mf.exists():
        raise SystemExit(f"{mf} not found")
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    builds = {}
    for p in sorted((path / "builds").glob("*.json")):
        b = json.loads(p.read_text(encoding="utf-8"))
        builds[b["build"]] = b
    return manifest, builds


def fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, (dict, list)):
        v = json.dumps(v, ensure_ascii=False, sort_keys=True)
    s = str(v).replace("|", "\\|").replace("\n", " ")
    return f"`{s}`" if s else "`\"\"`"


def fmt_params(params) -> str:
    if params is None:
        return "—"
    return "(" + ", ".join(f"{p['type']} {p['name']}@{p['storage']}" for p in params) + ")"


class Report:
    def __init__(self, max_examples: int):
        self.lines: list[str] = []
        self.max = max_examples

    def add(self, *lines: str) -> None:
        self.lines.extend(lines)

    def table(self, header: list[str], rows: list[list[str]], limit: int | None = None) -> None:
        shown = rows if limit is None else rows[:limit]
        self.add("| " + " | ".join(header) + " |", "|" + "---|" * len(header))
        for r in shown:
            self.add("| " + " | ".join(r) + " |")
        if len(shown) < len(rows):
            self.add(f"| … 외 {len(rows) - len(shown)}건 |" + " |" * (len(header) - 1))
        self.add("")


# ---------------------------------------------------------------- manifest

def compare_scalar_section(r: Report, title: str, a: dict, b: dict) -> bool:
    keys = sorted(set(a or {}) | set(b or {}))
    rows = [[k, fmt((a or {}).get(k)), fmt((b or {}).get(k))]
            for k in keys if (a or {}).get(k) != (b or {}).get(k)]
    if rows:
        r.add(f"**{title}**: 다름", "")
        r.table(["항목", "A", "B"], rows)
    else:
        r.add(f"- {title}: 같음")
    return bool(rows)


def diff_manifest(r: Report, ma: dict, mb: dict) -> None:
    r.add("## 1. 실행 조건 (manifest.json)", "")
    r.add(f"- A: `{ma['run_id']}` ({ma['started_at']} ~ {ma['finished_at']}, "
          f"exit {ma['exit_status']}, 검사 {'통과' if ma['checks']['ok'] else '실패'})")
    r.add(f"- B: `{mb['run_id']}` ({mb['started_at']} ~ {mb['finished_at']}, "
          f"exit {mb['exit_status']}, 검사 {'통과' if mb['checks']['ok'] else '실패'})")
    for tag, m in (("A", ma), ("B", mb)):
        for e in m["checks"]["errors"]:
            r.add(f"  - {tag} 검사 오류: {e}")
    r.add("")

    gk = ["version", "release_name", "build_date", "revision", "runtime_reported",
          "application_properties_sha256", "launch_properties_sha256"]
    compare_scalar_section(r, "Ghidra", {k: ma["ghidra"].get(k) for k in gk},
                           {k: mb["ghidra"].get(k) for k in gk})
    compare_scalar_section(r, "Java", ma.get("java"), mb.get("java"))

    ca, cb = ma["command"]["argv_normalized"], mb["command"]["argv_normalized"]
    if ca == cb:
        r.add("- analyzeHeadless 명령줄(실행별 경로 정규화): 같음")
    else:
        r.add("", "**analyzeHeadless 명령줄(실행별 경로 정규화)**: 다름", "")
        r.add("```", "A: " + " ".join(ca), "B: " + " ".join(cb), "```", "")
    compare_scalar_section(r, "환경 변수(정규화)", ma["command"]["environment_normalized"],
                           mb["command"]["environment_normalized"])

    ia = {i["path"]: i["sha256"] for i in ma["inputs"]}
    ib = {i["path"]: i["sha256"] for i in mb["inputs"]}
    compare_scalar_section(r, "입력 파일 SHA-256", ia, ib)
    compare_scalar_section(r, "스크립트 SHA-256", ma["scripts"], mb["scripts"])
    r.add("")

    oa, ob = ma["analysis_option_overrides"], mb["analysis_option_overrides"]
    r.add("### 사용자가 지정한 분석 옵션 (--option)", "")
    r.add(f"- A: {fmt(oa) if oa else '없음(기본값)'}")
    r.add(f"- B: {fmt(ob) if ob else '없음(기본값)'}", "")

    # Applied option values per build; identical differences across builds are grouped.
    r.add("### 실제 적용된 분석 옵션 차이 (빌드별)", "")
    grouped: dict[tuple, list[str]] = defaultdict(list)
    only = []
    for build in sorted(set(ma["builds"]) | set(mb["builds"])):
        ba, bb = ma["builds"].get(build), mb["builds"].get(build)
        if not ba or not bb:
            only.append(build)
            continue
        oa_, ob_ = ba["analysis_options"], bb["analysis_options"]
        for name in sorted(set(oa_) | set(ob_)):
            va = oa_.get(name, {}).get("value") if name in oa_ else None
            vb = ob_.get(name, {}).get("value") if name in ob_ else None
            if name not in oa_ or name not in ob_ or va != vb:
                key = (name, va if name in oa_ else "(없음)", vb if name in ob_ else "(없음)")
                grouped[key].append(build)
    for b in only:
        r.add(f"- {b}: 한쪽 실행에만 분석 조건이 있음")
    if grouped:
        all_builds = sorted(set(ma["builds"]) & set(mb["builds"]))
        rows = [[fmt(n), fmt(va), fmt(vb),
                 "전체" if sorted(bs) == all_builds else ", ".join(bs)]
                for (n, va, vb), bs in sorted(grouped.items())]
        r.table(["옵션", "A", "B", "빌드"], rows)
    else:
        r.add("- 모든 빌드에서 같음", "")

    nd = Counter()
    for tag, m in (("A", ma), ("B", mb)):
        for build, b in m["builds"].items():
            if b:
                nd[(tag, build)] = len(b["non_default_options"])
    r.add("기본값과 다른 옵션 수: " + ", ".join(
        f"{b} A={nd[('A', b)]}/B={nd[('B', b)]}"
        for b in sorted(set(ma["builds"]) | set(mb["builds"]))), "")


# ---------------------------------------------------------------- results

def func_key(f: dict) -> str:
    # External entries are synthetic (EXTERNAL:000000xx); match those by name instead.
    return f"ext:{f['name']}" if f["external"] else f["entry"]


def diff_build(r: Report, build: str, a: dict, b: dict) -> str:
    """Write a section for one build; return a one-line summary."""
    out: list[str] = []
    for k in TOP_FIELDS:
        if a.get(k) != b.get(k):
            out.append(f"- {k}: {fmt(a.get(k))} → {fmt(b.get(k))}")
    ca, cb = a["function_counts"], b["function_counts"]
    cnt = [f"{k} {ca.get(k)}→{cb.get(k)}" for k in ca if ca.get(k) != cb.get(k)]
    if cnt:
        out.append("- 함수 수: " + ", ".join(cnt))

    ma, mb = a["main"], b["main"]
    for k in ("found", "method", "name", "address", "size"):
        if ma.get(k) != mb.get(k):
            out.append(f"- main.{k}: {fmt(ma.get(k))} → {fmt(mb.get(k))}")
    cla = [c["resolved_name"] for c in ma["callees"]]
    clb = [c["resolved_name"] for c in mb["callees"]]
    if cla != clb:
        out.append(f"- main 호출 함수: 제거 {fmt(sorted(set(cla) - set(clb)))}, "
                   f"추가 {fmt(sorted(set(clb) - set(cla)))}")

    fa = {func_key(f): f for f in a["functions"]}
    fb = {func_key(f): f for f in b["functions"]}
    removed = sorted(set(fa) - set(fb))
    added = sorted(set(fb) - set(fa))
    if removed:
        out.append(f"- A에만 있는 함수 {len(removed)}개: "
                   + ", ".join(fa[k]["name"] for k in removed[:r.max])
                   + (" …" if len(removed) > r.max else ""))
    if added:
        out.append(f"- B에만 있는 함수 {len(added)}개: "
                   + ", ".join(fb[k]["name"] for k in added[:r.max])
                   + (" …" if len(added) > r.max else ""))

    field_counts = Counter()
    changed_funcs = []
    for k in sorted(set(fa) & set(fb)):
        x, y = fa[k], fb[k]
        fields = [f for f in FUNC_FIELDS if x.get(f) != y.get(f)]
        if fields:
            field_counts.update(fields)
            changed_funcs.append((x, y, fields))
    if changed_funcs:
        out.append(f"- 내용이 바뀐 함수 {len(changed_funcs)}개 (항목별: "
                   + ", ".join(f"{f} {n}" for f, n in field_counts.most_common()) + ")")

    if not out:
        r.add(f"### {build}: 차이 없음", "")
        return "차이 없음"
    r.add(f"### {build}", "", *out, "")
    if changed_funcs:
        rows = []
        for x, y, fields in changed_funcs:
            if "signature" in fields or "parameters" in fields:
                before = f"{fmt(x['signature'])} [{x.get('signature_source')}]"
                after = f"{fmt(y['signature'])} [{y.get('signature_source')}]"
                if x["signature"] == y["signature"]:
                    before, after = fmt_params(x["parameters"]), fmt_params(y["parameters"])
            else:
                f0 = fields[0]
                before, after = fmt(x.get(f0)), fmt(y.get(f0))
            rows.append([fmt(x["entry"]), fmt(y["name"]), ", ".join(fields), before, after])
        r.table(["entry", "이름(B)", "바뀐 항목", "A", "B"], rows, r.max)

    parts = []
    if cnt:
        parts.append("함수 수 변화")
    if removed or added:
        parts.append(f"함수 -{len(removed)}/+{len(added)}")
    if changed_funcs:
        parts.append(f"변경 함수 {len(changed_funcs)}개("
                     + ", ".join(f"{f} {n}" for f, n in field_counts.most_common(3)) + ")")
    if any(l.startswith("- main") for l in out):
        parts.append("main 변화")
    return "; ".join(parts) or "메타데이터 변화"


def diff_results(r: Report, ba: dict, bb: dict) -> None:
    body = Report(r.max)
    summary = []
    for build in sorted(set(ba) | set(bb)):
        if build not in ba or build not in bb:
            summary.append([build, f"{'B' if build not in ba else 'A'}에만 결과 있음"])
            continue
        summary.append([build, diff_build(body, build, ba[build], bb[build])])
    r.add("## 2. 결과 JSON (builds/*.json)", "")
    r.table(["빌드", "요약"], summary)
    r.add(*body.lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_a", type=Path)
    ap.add_argument("run_b", type=Path)
    ap.add_argument("--max-examples", type=int, default=15,
                    help="rows/names shown per list (default 15)")
    ap.add_argument("--output", type=Path, help="also write the summary to this file")
    args = ap.parse_args()

    ma, ba = load_run(args.run_a)
    mb, bb = load_run(args.run_b)
    r = Report(args.max_examples)
    r.add(f"# 실행 비교: A=`{ma['run_id']}` / B=`{mb['run_id']}`", "")
    diff_manifest(r, ma, mb)
    diff_results(r, ba, bb)
    text = "\n".join(r.lines).rstrip() + "\n"
    print(text, end="")
    if args.output:
        args.output.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
