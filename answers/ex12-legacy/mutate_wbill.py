#!/usr/bin/env python3
"""차분 테스트가 얼마나 촘촘한지 재는 돌연변이 검사 (32장).

ref_wbill.py의 규칙 하나를 틀리게 바꾼 사본을 만들고, diff_wbill.py가 원본과의 차이를 잡는지 본다.
사용: mutate_wbill.py <바이너리> [횟수] [극단 입력 비율]
"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIFF = HERE.parent.parent / "scripts" / "verify" / "diff_wbill.py"

MUTANTS = [
    ("7·8월 완화 없음", "25 if month in (7, 8) else 20", "20"),
    ("v2 체크섬을 보정 전 바이트로", "sum=(sum(mem) & 0xFFFFFFFF) ^ KEY", "sum=(sum(body) & 0xFFFFFFFF) ^ KEY"),
    ("검침 중복 시 첫 줄", "                value = v\n", "                value = v if value is None else value\n"),
    ("복지 감면 상한 없음", "min(cdiv(water * 50, 100), 10000)", "cdiv(water * 50, 100)"),
    ("자동이체 문턱 초과로", "current >= 10000", "current > 10000"),
    ("한 바퀴 문턱 9000 초과로", "elif prev >= 9000:", "elif prev > 9000:"),
    ("누수 문턱 이상으로", "current > 2 * last", "current >= 2 * last"),
    ("가산금 반올림", "surcharge = cdiv(arr * 3, 100)", "surcharge = (arr * 3 + 50) // 100"),
    ("fgets 조각 255바이트", "pos + 127", "pos + 255"),
    ("세대수 0을 0으로", "hh or 1", "hh"),
]


def main():
    binary = sys.argv[1]
    n = sys.argv[2] if len(sys.argv) > 2 else "500"
    edge = sys.argv[3] if len(sys.argv) > 3 else "0"
    src = (HERE / "ref_wbill.py").read_text(encoding="utf-8")
    caught = 0
    with tempfile.TemporaryDirectory() as d:
        for name, old, new in MUTANTS:
            assert src.count(old) >= 1, name
            path = Path(d) / "mutant.py"
            path.write_text(src.replace(old, new), encoding="utf-8")
            r = subprocess.run([sys.executable, str(DIFF), binary, str(path), n, "32", "--edge", edge],
                               capture_output=True, text=True)
            first = r.stdout.splitlines()[0] if r.stdout else r.stderr.strip()[-80:]
            hit = r.returncode != 0
            caught += hit
            print("%-24s %s  %s" % (name, "잡음" if hit else "놓침", first))
    print("잡은 돌연변이 %d/%d" % (caught, len(MUTANTS)))


if __name__ == "__main__":
    main()
