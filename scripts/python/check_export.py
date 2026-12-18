#!/usr/bin/env python3
"""export_analysis.py가 내보낸 CSV를 nm·objdump·readelf 결과와 대조한다 (27장).

사용법: python3 check_export.py <출력 폴더> <심볼이-있는-바이너리> [이미지베이스(기본 0x100000)]

- 함수: functions.csv의 내부 함수(진입 주소·크기)를 nm -S의 코드 심볼과 비교
- 호출: calls.csv의 호출 명령 주소와 대상 주소를 objdump의 call 명령과 비교
  (레지스터·메모리를 거치는 간접 call은 objdump에 대상이 없으므로 "참고"로 따로 센다.
   다른 함수 시작으로 가는 jmp는 내보내기 규칙에서 뺐으므로 "규칙 밖"으로 보여 준다.)
- 문자열: .rodata 문자열마다 그 주소를 피연산자로 쓰는 명령을 strings.csv의 참조 명령과 비교
- 형식: functions.json과 functions.csv가 같은 함수 목록인지 확인
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def hexaddr(s):
    """'0010123c' 같은 프로그램 안 주소만 정수로 바꾼다. 'EXTERNAL:...'은 None."""
    return int(s, 16) if re.fullmatch(r"[0-9a-fA-F]+", s or "") else None


def main():
    out, binary = Path(sys.argv[1]), sys.argv[2]
    base = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x100000
    funcs = read_csv(out / "functions.csv")
    calls = read_csv(out / "calls.csv")
    strs = read_csv(out / "strings.csv")
    bad = 0

    # 0. JSON과 CSV가 같은 목록인지
    js = json.load(open(out / "functions.json", encoding="utf-8"))
    if [(r["entry"], r["name"]) for r in js] != [(r["entry"], r["name"]) for r in funcs]:
        print("  불일치 functions.json과 functions.csv의 함수 목록이 다릅니다")
        bad += 1
    print(f"[형식] functions.json {len(js)}개, functions.csv {len(funcs)}개")

    # 1. 내부 함수와 nm
    nm = {}
    for line in run("nm", "-S", "--defined-only", binary).splitlines():
        p = line.split()
        if p[-2] in ("t", "T"):
            nm[int(p[0], 16) + base] = (p[-1], int(p[1], 16) if len(p) == 4 else None)
    internal = {hexaddr(r["entry"]): r for r in funcs if r["kind"] == "internal"}
    print(f"[함수] 내부 함수 {len(internal)}개, nm 코드 심볼 {len(nm)}개")
    for a in sorted(set(nm) | set(internal)):
        r, n = internal.get(a), nm.get(a)
        if not r or not n:
            print(f"  불일치 {a:08x}: 내보내기={r and r['name']} nm={n and n[0]}")
            bad += 1
        elif n[1] is not None and int(r["size"]) != n[1]:
            print(f"  불일치 {a:08x} {n[0]}: 크기 {r['size']} / nm {n[1]}")
            bad += 1

    # 2. 호출 명령과 objdump
    dis = run("objdump", "-d", "--no-show-raw-insn", binary)
    direct, indirect, jumps, cur = {}, set(), [], None
    starts = {a for a in nm}
    for line in dis.splitlines():
        m = re.match(r"^([0-9a-f]+) <(.+)>:$", line)
        if m:
            cur = m.group(2)
            continue
        m = re.match(r"\s*([0-9a-f]+):\s+(call|jmp)\s+(\S+)(?: <([^>]+)>)?", line)
        if not m or cur is None or cur.endswith("@plt") or cur.startswith(".plt"):
            continue
        site = int(m.group(1), 16) + base
        if m.group(3).startswith("*"):
            if m.group(2) == "call":
                indirect.add(site)
            continue
        target = int(m.group(3), 16) + base
        name = (m.group(4) or "").split("@")[0].split("+")[0]
        if m.group(2) == "call":
            direct[site] = (target, name)
        elif target in starts and name != cur:
            jumps.append((cur, name, site))
    got = {int(r["call_address"], 16): r for r in calls}
    same = note = 0
    for site in sorted(set(direct) | set(got)):
        r, d = got.get(site), direct.get(site)
        if r and d and hexaddr(r["callee_entry"]) == d[0]:
            same += 1
        elif r and site in indirect:
            print(f"  참고 {site:08x}: objdump는 간접 call, 내보내기는 {r['callee']}")
            note += 1
        else:
            print(f"  불일치 {site:08x}: 내보내기={r and r['callee']} objdump={d and d[1]}")
            bad += 1
    print(f"[호출] objdump 직접 call {len(direct)}개 중 {same}개 일치, 간접 call 참고 {note}개")
    for caller, callee, site in jumps:
        print(f"  규칙 밖 {site:08x}: {caller} → {callee} (jmp, 내보내기 규칙에서 뺌)")

    # 3. .rodata 문자열 참조와 objdump
    sec = run("readelf", "-SW", binary)
    ro_addr = int(re.search(r"\.rodata\s+PROGBITS\s+([0-9a-f]+)", sec).group(1), 16)
    ro = {}
    for line in run("readelf", "-p", ".rodata", binary).splitlines():
        m = re.match(r"\s*\[\s*([0-9a-f]+)\]\s+(.*)$", line)
        if m:
            ro[ro_addr + int(m.group(1), 16) + base] = m.group(2)
    want = {a: set() for a in ro}
    for line in dis.splitlines():
        m = re.match(r"\s*([0-9a-f]+):.*#\s*([0-9a-f]+)\b", line)
        if m and int(m.group(2), 16) + base in want:
            want[int(m.group(2), 16) + base].add(int(m.group(1), 16) + base)
    have = {}
    for r in strs:
        a = hexaddr(r["address"])
        have.setdefault(a, set())
        if r["ref_address"]:
            have[a].add(int(r["ref_address"], 16))
    same = 0
    for a in sorted(ro):
        if have.get(a) == want[a]:
            same += 1
        else:
            print(f"  불일치 {a:08x} {ro[a]!r}: 내보내기 {sorted(map(hex, have.get(a, [])))}"
                  f" objdump {sorted(map(hex, want[a]))}")
            bad += 1
    print(f"[문자열] .rodata 문자열 {len(ro)}개 중 {same}개의 참조 명령 일치")
    print("결과:", "모두 일치" if bad == 0 else f"불일치 {bad}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
