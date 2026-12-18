#!/usr/bin/env python3
"""Read the per-build JSON files written by run_batch.sh and produce report.md.

run_batch.sh calls this with --out-dir runs/<run-id>/builds --report runs/<run-id>/report.md.
"""

import argparse
import json
from pathlib import Path


def short_name(name: str) -> str:
    """'<EXTERNAL>::puts' -> 'puts', 'MSVCRT.DLL::atol' -> 'atol'."""
    return name.rsplit("::", 1)[-1]


def callee_label(c: dict) -> str:
    label = short_name(c["resolved_name"])
    return f"{label} (ext)" if c["external"] else label


def esc(text: str) -> str:
    return str(text).replace("|", "\\|")


def load_builds(out_dir: Path) -> list[dict]:
    builds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_dir.glob("*.json"))]
    if not builds:
        raise SystemExit(f"no JSON files in {out_dir}; run ./run_batch.sh first")
    return sorted(builds, key=lambda b: b["build"])


def render(builds: list[dict]) -> str:
    lines = [
        "# 빌드 비교 보고서",
        "",
        "Ghidra headless 자동 분석 결과(`builds/*.json`)에서 생성했습니다. "
        "분석 조건(Ghidra·Java 버전, 명령줄, 분석 옵션)은 같은 폴더의 `manifest.json`에 있습니다.",
        "",
        "- 함수 수: 전체(내부 함수 + 외부 함수). 괄호 안은 내부 비-썽크 / 썽크 / 외부.",
        "- FUN_: 내부 함수 중 이름이 `FUN_`으로 시작하는(심볼 없는) 함수 수.",
        "- main 크기: Ghidra가 분석한 main 본문의 바이트 수.",
        "- main 호출 함수: main에서 직접 호출하는 함수. 썽크는 대상 함수로 풀었고 `(ext)`는 외부 라이브러리 함수.",
        "",
        "## 요약표",
        "",
        "| 빌드 | 언어 / 컴파일러 스펙 | 함수 수 | FUN_ 수 | main 주소 | main 크기 | main 찾은 방법 | main이 호출하는 함수 |",
        "|---|---|---:|---:|---|---:|---|---|",
    ]
    for b in builds:
        c = b["function_counts"]
        m = b["main"]
        counts = f"{c['total']} ({c['internal_non_thunk']}/{c['thunks']}/{c['external']})"
        if m["found"]:
            callees = ", ".join(callee_label(x) for x in m["callees"]) or "-"
            main_cells = [m["address"], str(m["size"]), m["method"], callees]
        else:
            main_cells = ["찾지 못함", "-", "-", "-"]
        row = [b["build"], f"{b['language_id']} / {b['compiler_spec_id']}", counts,
               str(c["unnamed_fun"]), *main_cells]
        lines.append("| " + " | ".join(esc(x) for x in row) + " |")

    lines += [
        "",
        "## 빌드 정보",
        "",
        "| 빌드 | 파일 | 형식 | SHA-256 |",
        "|---|---|---|---|",
    ]
    for b in builds:
        lines.append(f"| {esc(b['build'])} | {esc(b['file_name'])} | "
                     f"{esc(b['executable_format'])} | `{b['sha256']}` |")

    lines += [
        "",
        "## main 호출 함수 비교",
        "",
        "각 함수를 main이 직접 호출하면 ✓. 이름은 썽크·라이브러리 접두어를 뗀 이름입니다.",
        "",
    ]
    names = sorted({short_name(x["resolved_name"]) for b in builds for x in b["main"]["callees"]})
    lines.append("| 함수 | " + " | ".join(esc(b["build"]) for b in builds) + " |")
    lines.append("|---|" + "---|" * len(builds))
    for n in names:
        marks = ["✓" if any(short_name(x["resolved_name"]) == n for x in b["main"]["callees"])
                 else "" for b in builds]
        lines.append(f"| {esc(n)} | " + " | ".join(marks) + " |")

    return "\n".join(lines) + "\n"


def main() -> None:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=here / "out")
    ap.add_argument("--report", type=Path, default=here / "report.md")
    args = ap.parse_args()

    builds = load_builds(args.out_dir)
    args.report.write_text(render(builds), encoding="utf-8")
    print(f"wrote {args.report} ({len(builds)} builds)")


if __name__ == "__main__":
    main()
