#!/usr/bin/env python3
"""보고서에 적힌 0x 주소가 바이너리의 어디를 가리키는지 분류한다.

Ghidra는 PIE ELF를 0x100000에 올리므로 파일 기준 주소(objdump)에 0x100000을 더해 비교한다.
사용법: python3 addr_check.py <바이너리> <report.md>...
"""
import re
import subprocess
import sys

BASE = 0x100000


def load(binary):
    insns = set()
    out = subprocess.run(["objdump", "-d", "-M", "intel", binary], capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = re.match(r"\s+([0-9a-f]+):\t", line)
        if m:
            insns.add(int(m.group(1), 16) + BASE)
    secs = []
    out = subprocess.run(["objdump", "-h", binary], capture_output=True, text=True).stdout
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 4 and p[0].isdigit():
            vma, size = int(p[3], 16), int(p[2], 16)
            if vma:
                secs.append((p[1], vma + BASE, vma + BASE + size))
    ro = {}
    out = subprocess.run(["objdump", "-s", "-j", ".rodata", binary], capture_output=True, text=True).stdout
    for line in out.splitlines():
        m = re.match(r" ([0-9a-f]{4,}) ((?:[0-9a-f]{2,8} ){1,4})", line)
        if m:
            a = int(m.group(1), 16) + BASE
            for b in bytes.fromhex(m.group(2).replace(" ", "")):
                ro[a] = b
                a += 1
    return insns, secs, ro


def classify(a, insns, secs, ro):
    for name, lo, hi in secs:
        if lo <= a < hi:
            if name == ".text":
                return "명령 시작" if a in insns else "명령 중간"
            if name == ".rodata" and a in ro:
                start = ro.get(a - 1, 0) == 0 and ro[a] != 0
                return "문자열 시작" if start else "rodata 기타"
            return f"데이터({name})"
    if a < BASE and (a + BASE) in insns:
        return "기준주소 빠짐"
    return "범위 밖"


def main():
    insns, secs, ro = load(sys.argv[1])
    for path in sys.argv[2:]:
        text = open(path, encoding="utf-8").read()
        addrs = re.findall(r"0x[0-9a-fA-F]{4,}", text)
        uniq = sorted(set(int(x, 16) for x in addrs))
        kinds = {}
        odd = []
        for a in uniq:
            k = classify(a, insns, secs, ro)
            kinds[k] = kinds.get(k, 0) + 1
            if k in ("명령 중간", "범위 밖", "기준주소 빠짐", "rodata 기타"):
                odd.append(f"{a:#x}:{k}")
        tags = {t: len(re.findall(r"\[" + t + r"\]", text)) for t in ("관찰", "추론", "미확인")}
        print(f"{path.split('/')[-1]}: 주소표기 {len(addrs)}회 고유 {len(uniq)} {kinds} 태그 {tags}")
        if odd:
            print("  확인 필요: " + " ".join(odd))


if __name__ == "__main__":
    main()
