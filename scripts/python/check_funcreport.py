#!/usr/bin/env python3
"""FuncReport.java가 만든 Markdown 보고서를 nm·objdump·readelf 결과와 대조한다 (26장).

사용법: python3 check_funcreport.py <보고서.md> <심볼이-있는-바이너리> [이미지베이스(기본 0x100000)]

- 내부 함수: 진입 주소·이름·크기를 nm -S와 비교
- 호출 관계: 내부 함수가 직접 call하거나 다른 함수 시작으로 jmp하는 대상을 objdump와 비교
  (레지스터·메모리를 거치는 간접 호출·점프는 따로 센다)
- 문자열 참조: .rodata 문자열마다 그 주소를 피연산자로 쓰는 명령을 objdump와 비교
"""
import re
import subprocess
import sys


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def unmd(s):
    s = s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return re.sub(r"\\(.)", r"\1", s).strip()


def tables(md):
    """보고서의 표를 절 제목별 (머리글, 행 목록)으로 돌려준다."""
    out, sec = {}, None
    for line in md.splitlines():
        if line.startswith("## "):
            sec = line[3:].strip()
            out[sec] = []
        elif sec and line.startswith("|") and not line.startswith("|---"):
            cells = [unmd(c) for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            out[sec].append(cells)
    return {k: (v[0], v[1:]) for k, v in out.items() if v}


def plain(name):
    name = name.split(" → ")[0]
    return name.replace("<EXTERNAL>::", "")


def main():
    report, binary = sys.argv[1], sys.argv[2]
    base = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x100000
    t = tables(open(report, encoding="utf-8").read())
    fh, funcs = next(v for k, v in t.items() if k.startswith("1."))
    sh, strs = next(v for k, v in t.items() if k.startswith("2."))
    col = lambda head, *names: next(i for i, h in enumerate(head) if any(n in h for n in names))
    fn, fs, fc = col(fh, "Name"), col(fh, "Size"), col(fh, "Callees")
    ss = col(sh, "sites", "instructions")
    bad = 0

    # 1. 내부 함수와 nm
    nm = {}
    for line in run("nm", "-S", "--defined-only", binary).splitlines():
        p = line.split()
        if p[-2] in ("t", "T"):
            size = int(p[1], 16) if len(p) == 4 else None
            nm[int(p[0], 16) + base] = (p[-1], size)
    # 내부 함수: 프로그램 안의 주소에 있고, 외부 함수로 이어지는 썽크가 아닌 항목
    internal = {int(r[0], 16): r for r in funcs
                if re.fullmatch(r"[0-9a-f]+", r[0]) and not r[fn].startswith("<EXTERNAL>")}
    print(f"[함수] 보고서 내부 함수 {len(internal)}개, nm 코드 심볼 {len(nm)}개")
    for a in sorted(set(nm) | set(internal)):
        r, n = internal.get(a), nm.get(a)
        if not r or not n:
            print(f"  불일치 {a:08x}: 보고서={r and r[1]} nm={n and n[0]}")
            bad += 1
            continue
        if plain(r[fn]) != n[0] or (n[1] is not None and int(r[fs]) != n[1]):
            print(f"  불일치 {a:08x}: 보고서 {plain(r[fn])}/{r[fs]} nm {n[0]}/{n[1]}")
            bad += 1

    # 2. 직접 호출과 objdump
    dis = run("objdump", "-d", "--no-show-raw-insn", binary)
    calls, cur, indirect = {}, None, {}
    for line in dis.splitlines():
        m = re.match(r"^([0-9a-f]+) <(.+)>:$", line)
        if m:
            cur = m.group(2)
            calls[cur], indirect[cur] = set(), 0
            continue
        m = re.search(r"\s(call|jmp)\s+[0-9a-f]+ <([^>@+]+)", line)
        if m and cur and m.group(2) != cur:
            calls[cur].add(m.group(2))
        elif cur and re.search(r"\s(call|jmp)\s+\*", line):
            indirect[cur] += 1
    same = 0
    for r in internal.values():
        name = plain(r[fn])
        got = {plain(c.strip()) for c in r[fc].split(",") if c.strip()}
        want = calls.get(name, set())
        if got == want:
            same += 1
        elif want <= got and indirect.get(name):
            print(f"  참고 {name}: 보고서에만 {sorted(got - want)} (objdump 간접 호출·점프 {indirect[name]}개)")
            same += 1
        else:
            print(f"  불일치 {name}: 보고서 {sorted(got)} objdump {sorted(want)}")
            bad += 1
    print(f"[호출] 내부 함수 {len(internal)}개 중 {same}개 일치")

    # 3. .rodata 문자열 참조와 objdump
    ro = {}
    sec = run("readelf", "-SW", binary)
    ro_addr = int(re.search(r"\.rodata\s+PROGBITS\s+([0-9a-f]+)", sec).group(1), 16)
    for line in run("readelf", "-p", ".rodata", binary).splitlines():
        m = re.match(r"\s*\[\s*([0-9a-f]+)\]\s+(.*)$", line)
        if m:
            ro[ro_addr + int(m.group(1), 16) + base] = m.group(2)
    want = {a: set() for a in ro}
    for line in dis.splitlines():
        m = re.match(r"\s*([0-9a-f]+):.*#\s*([0-9a-f]+)\b", line)
        if m and int(m.group(2), 16) + base in want:
            want[int(m.group(2), 16) + base].add(int(m.group(1), 16) + base)
    rows = {int(r[0], 16): r for r in strs if re.fullmatch(r"[0-9a-f]+", r[0])}
    same = 0
    for a in sorted(ro):
        r = rows.get(a)
        got = set()
        if r:
            got = {int(x, 16) for x in re.findall(r"([0-9a-f]{8}) \(", r[ss])}
        if r and got == want[a]:
            same += 1
        else:
            print(f"  불일치 {a:08x} {ro[a]!r}: 보고서 {sorted(map(hex, got))} objdump {sorted(map(hex, want[a]))}")
            bad += 1
    print(f"[문자열] .rodata 문자열 {len(ro)}개 중 {same}개의 참조 명령 일치")
    print("결과:", "모두 일치" if bad == 0 else f"불일치 {bad}건")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
