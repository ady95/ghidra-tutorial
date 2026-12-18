#!/usr/bin/env python3
"""wbill 원본 바이너리와 Python 재구현을 무작위 입력으로 비교한다 (32장).

사용: diff_wbill.py <바이너리> <구현.py> <횟수> [시드] [--edge <비율>] [--keep <폴더>]

먼저 명세서의 경계마다 바로 아래·위 값을 넣은 고정 경계 시험을 돌린다. 그다음
매번 고객 파일, 검침 파일, 청구 월을 무작위로 만들고 두 프로그램을 같은 인자로 실행해
종료 코드, 표준 출력, 표준 오류, CSV 파일을 바이트 단위로 비교한다.
--edge 0.3을 주면 30%는 극단 입력(부호·큰 수·긴 줄·CR이 섞인 검침, 이상한 청구 월,
한글 이름, 깨진 머리, 잘못된 인자, 없는 파일)으로 만든다. 불일치가 나오면 고객과 검침 줄을 하나씩 지워 가며 불일치가 남는 가장 작은 입력으로 줄인다.
--keep을 주면 줄인 반례를 그 폴더에 파일로 남긴다.
"""
import random
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HEADER = struct.Struct("<4sHHII")
RECORD = struct.Struct("<I20sBBBBIiHHII")
KEY = 0x5A5A5A5A
NAMES = [b"KIM HANA", b"GARAM VILLA", b"LEE JUNHO", b"PARK SORA", b"NURI LAUNDRY",
         b"HANUL BATH", b"SEO TAEYANG", b"A" * 20, b"", b"OH"]
# 극단 입력(edge)에서 쓰는 이름: UTF-8 한글(20바이트에서 글자 중간이 잘림 포함), 비정상 바이트
EDGE_NAMES = ["가람빌라".encode(), "가나다라마바사".encode(), b"\xff\xfeBAD", b" LEADING SPACE"]


def rand_customer(rng, cid, edge=False):
    prev = rng.choice([rng.randrange(0, 10000), rng.randrange(8990, 10000), rng.randrange(0, 50)])
    if edge and rng.random() < 0.3:
        return dict(
            id=cid, name=rng.choice(EDGE_NAMES + NAMES), type=rng.choice([1, 2, 3, 255]),
            meter=rng.choice([0, 15, 255]), flags=rng.choice([0xFF, 0x7F, 0x87, 1, 4]),
            hh=rng.choice([0, 1, 255]), prev=rng.choice([prev, 9000, 8999, 50000, 0xFFFFFFFF]),
            arrears=rng.choice([-2 ** 31, 2 ** 31 - 1, -1, 1, 33, 34, -100000000]),
            months=rng.choice([2, 3, 0xFFFF]), last=rng.choice([0, 1, 0xFFFFFFFF, 5000]))
    return dict(
        id=cid,
        name=rng.choice(NAMES),
        type=rng.choices([1, 2, 3, 0, 4], [60, 20, 10, 5, 5])[0],
        meter=rng.choice([13, 15, 16, 20, 21, 25, 26, 32, 33, 40, 41, 50, 0, 255]),
        flags=rng.choice([0, 0, 0, 1, 2, 4, 3, 5, 6, 7, 0x80, 0x81, 0x08, 0x40]),
        hh=rng.choice([1, 1, 1, 0, 2, 5, 8, 30, 255]),
        prev=prev,
        arrears=rng.choice([0, 0, 0, rng.randrange(1, 300000), -rng.randrange(1, 100000), 33, -1]),
        months=rng.choice([0, 0, 1, 2, 3, 4, 12]),
        last=rng.choice([0, rng.randrange(1, 200000), rng.randrange(1, 20000)]),
    )


EDGE_VALUES = ["+12", "-5", "4294967296", "4294967297", "18446744073709551616", "-4294967295",
               "  7", "0009999", "12abc", "1e3"]


def rand_reading(rng, c, edge=False):
    if edge and rng.random() < 0.4:
        form = rng.choice(["%u %s", "%u\t%s", "  %u %s", "%u %s\r", "%u" + " " * 125 + "%s",
                           "%u %s" + " " * 130 + "99", "+%u %s"])
        return form % (c["id"], rng.choice(EDGE_VALUES + [str(c["prev"] + 3)]))
    r = rng.random()
    if r < 0.70:
        v = c["prev"] + rng.choice([0, 1, rng.randrange(0, 60), rng.randrange(0, 400), rng.randrange(0, 3000)])
        v %= 10000
    elif r < 0.85:
        v = rng.randrange(0, 10000)
    else:
        v = rng.choice([9999, 10000, 12345, 0])
    sep = rng.choice([" ", " ", "\t", "  "])
    vs = rng.choice(["%u", "%04u"]) % v
    return "%u%s%s" % (c["id"], sep, vs)


def rand_case(rng, edge_rate=0.0):
    edge = rng.random() < edge_rate
    n = rng.randrange(0, 13)
    base = 10010000
    spread = 6 if edge else 40          # 극단 입력은 같은 고객번호가 자주 겹치게 한다
    custs = [rand_customer(rng, base + rng.randrange(1, spread), edge) for _ in range(n)]
    lines = []
    for c in custs:
        k = rng.choices([0, 1, 2], [15, 75, 10])[0]
        lines += [rand_reading(rng, c, edge) for _ in range(k)]
    for _ in range(rng.randrange(0, 4)):
        lines.append(rng.choice(["# comment", "", "garbage", "%u" % (base + 1), "%u 12 34" % (base + 2),
                                 "  %u 5" % (base + 3), "%u,7" % (base + 4), "-1 -1", "%u 0040" % (base + 99)]))
    rng.shuffle(lines)
    month = rng.randrange(1, 13)
    ym = rng.choices(["%04d%02d" % (rng.choice([2026, 2025, 1990, 2099]), month),
                      "202613", "202600", "198912", "20261", "2026-1", "abcdef"], [90, 2, 2, 2, 2, 1, 1])[0]
    if edge and rng.random() < 0.3:
        ym = rng.choice([" 20261", "2026 7", "20261a", "1990+1", "+20261", "2026\t8", "202608 "[:6], "0" * 6])
    cmd = rng.choices(["bill", "bill-o", "list", "check"], [55, 25, 10, 10])[0]
    if edge and rng.random() < 0.2:
        cmd = rng.choice(["noread", "badcsv", "few", "many", "LIST", "o-first", "nocust"])
    hdr = "ok"
    if edge and rng.random() < 0.2:
        hdr = rng.choice(["magic", "v1", "v4", "many", "trunc", "tail"])
    return dict(version=rng.choices([3, 2], [85, 15])[0], created=rng.choice([20261031, 19991231, 99]),
                bad_sum=rng.random() < 0.05, custs=custs, lines=lines, ym=ym, cmd=cmd, hdr=hdr)


def cust(cid, typ=1, meter=15, flags=0, hh=1, prev=1000, arrears=0, months=0, last=0, name=b"TEST"):
    return dict(id=cid, name=name, type=typ, meter=meter, flags=flags, hh=hh, prev=prev,
                arrears=arrears, months=months, last=last)


def boundary_cases():
    """명세서의 경계(이상/초과)마다 경계 바로 아래·위를 고정 입력으로 만든다.
    무작위 입력은 '정확히 경계'인 값을 거의 만들지 못하기 때문이다."""
    B = 30000000
    cs = [
        cust(B + 1, prev=1000, last=9180),            # 18㎥ → 당월 18,360 = 지난 기준의 정확히 2배: LEAK? 아님
        cust(B + 2, prev=1000, last=9179),            # 2배 초과: LEAK?
        cust(B + 3, flags=1, hh=3, prev=1000),        # 44㎥ 복지: 상수도요금 정확히 20,000 → 감면 10,000
        cust(B + 4, flags=1, hh=3, prev=1000),        # 45㎥: 상한 적용
        cust(B + 5, prev=9000), cust(B + 6, prev=8999),   # 한 바퀴 문턱
        cust(B + 7, prev=0), cust(B + 8, prev=0),     # 검침 9999 / 10000
        cust(B + 9, arrears=33), cust(B + 10, arrears=34), cust(B + 11, arrears=1001),
        cust(B + 12, months=2), cust(B + 13, months=3),
        cust(B + 14, hh=0, prev=0), cust(B + 15, arrears=-100000),
        cust(B + 16, typ=2, prev=0), cust(B + 17, typ=2, prev=0),
        cust(B + 18, typ=2, prev=0), cust(B + 19, typ=2, prev=0),
        cust(B + 20, prev=0), cust(B + 21, prev=0), cust(B + 22, prev=0), cust(B + 23, prev=0),
    ] + [cust(B + 30 + i, meter=m, prev=0) for i, m in enumerate([15, 16, 20, 21, 25, 26, 32, 33, 40, 41])]
    read = {1: 1018, 2: 1018, 3: 1044, 4: 1045, 5: 10, 6: 10, 7: 9999, 8: 10000, 9: 1010, 10: 1010,
            11: 1010, 12: 1010, 13: 1010, 14: 25, 15: 1003, 16: 50, 17: 51, 18: 300, 19: 301,
            20: 20, 21: 21, 22: 25, 23: 26}
    lines = ["%d %d" % (B + k, v) for k, v in read.items()]
    lines += ["%d 5" % (B + 30 + i) for i in range(10)]
    lines.append("%d 0007" % (B + 20) + " " * (127 - 13))        # 정확히 127바이트 줄(줄바꿈 제외)
    lines.append("%d 0007" % (B + 21) + " " * (128 - 13))        # 128바이트: 줄바꿈이 다음 조각으로
    cases = []
    for ym in ("202611", "202606", "202607", "202608", "202609"):
        for cmd in ("bill-o", "list", "check"):
            if cmd != "bill-o" and ym != "202611":
                continue
            cases.append(dict(version=3, created=20261031, bad_sum=False, custs=cs, lines=lines,
                              ym=ym, cmd=cmd, hdr="ok"))
    return cases


def build_files(case, d):
    body = b"".join(RECORD.pack(c["id"], c["name"], c["type"], c["meter"], c["flags"], c["hh"],
                                c["prev"], c["arrears"], c["months"], 0, c["last"], 0) for c in case["custs"])
    s = (sum(body) & 0xFFFFFFFF) ^ KEY
    if case["bad_sum"]:
        s ^= 1
    hdr = case.get("hdr", "ok")
    magic = b"WBC2" if hdr == "magic" else b"WBC1"
    version = {"v1": 1, "v4": 4}.get(hdr, case["version"])
    count = {"many": 501, "trunc": len(case["custs"]) + 1}.get(hdr, len(case["custs"]))
    tail = b"\x01\x02\x03" if hdr == "tail" else b""
    (d / "c.dat").write_bytes(HEADER.pack(magic, version, count, case["created"], s) + body + tail)
    (d / "r.txt").write_bytes("".join(l + "\n" for l in case["lines"]).encode("latin-1"))
    extra = {"noread": ["bill", "c.dat", "none.txt", case["ym"]],
             "badcsv": ["bill", "c.dat", "r.txt", case["ym"], "-o", "nodir/out.csv"],
             "few": ["bill", "c.dat", "r.txt"],
             "many": ["list", "c.dat", "r.txt"],
             "LIST": ["LIST", "c.dat"],
             "o-first": ["bill", "-o", "out.csv", "c.dat", "r.txt", case["ym"]],
             "nocust": ["bill", "none.dat", "r.txt", case["ym"]]}
    if case["cmd"] in extra:
        return extra[case["cmd"]]
    if case["cmd"] == "list":
        return ["list", "c.dat"]
    if case["cmd"] == "check":
        return ["check", "c.dat"]
    args = ["bill", "c.dat", "r.txt", case["ym"]]
    return args + ["-o", "out.csv"] if case["cmd"] == "bill-o" else args


def run(prog, case):
    d = Path(tempfile.mkdtemp(prefix="dw-"))
    try:
        args = build_files(case, d)
        cmd = [prog] if not prog.endswith(".py") else [sys.executable, prog]
        r = subprocess.run(cmd + args, cwd=d, capture_output=True, timeout=10)
        csv = (d / "out.csv").read_bytes() if (d / "out.csv").exists() else None
        return dict(exit=r.returncode, stdout=r.stdout, stderr=r.stderr, csv=csv)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def differs(a, b):
    return [k for k in ("exit", "stdout", "stderr", "csv") if a[k] != b[k]]


def shrink(binary, impl, case):
    def bad(c):
        return differs(run(binary, c), run(impl, c))
    changed = True
    while changed:
        changed = False
        for key in ("custs", "lines"):
            i = 0
            while i < len(case[key]):
                trial = dict(case, **{key: case[key][:i] + case[key][i + 1:]})
                if bad(trial):
                    case, changed = trial, True
                else:
                    i += 1
    return case


def args_of(case):
    d = Path(tempfile.mkdtemp(prefix="dw-"))
    try:
        return build_files(case, d)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def show(case, a, b, kinds):
    print("  명령:", " ".join(args_of(case)))
    print("  고객 파일: version %d, %d명%s" % (case["version"], len(case["custs"]),
                                              ", checksum 틀림" if case["bad_sum"] else ""))
    for c in case["custs"]:
        print("    ", {k: c[k] for k in c if k != "name"})
    print("  검침 줄:", case["lines"])
    for k in kinds:
        print("  [%s] 원본: %r" % (k, a[k]))
        print("  [%s] 구현: %r" % (k, b[k]))


def main():
    argv = sys.argv[1:]
    keep = None
    if "--keep" in argv:
        i = argv.index("--keep")
        keep = Path(argv[i + 1])
        del argv[i:i + 2]
    edge_rate = 0.0
    if "--edge" in argv:
        i = argv.index("--edge")
        edge_rate = float(argv[i + 1])
        del argv[i:i + 2]
    binary, impl, n = argv[0], argv[1], int(argv[2])
    seed = int(argv[3]) if len(argv) > 3 else 32
    binary = str(Path(binary).resolve())
    impl = str(Path(impl).resolve())
    rng = random.Random(seed)
    fixed = boundary_cases()
    fixed_bad = [c for c in fixed if differs(run(binary, c), run(impl, c))]
    print("경계 시험 %d/%d" % (len(fixed) - len(fixed_bad), len(fixed)))
    same, kinds_count, fails = 0, {}, list(fixed_bad)
    for _ in range(n):
        case = rand_case(rng, edge_rate)
        a, b = run(binary, case), run(impl, case)
        kinds = differs(a, b)
        if not kinds:
            same += 1
            continue
        for k in kinds:
            kinds_count[k] = kinds_count.get(k, 0) + 1
        fails.append(case)
    print("일치 %d/%d (%.1f%%)" % (same, n, 100.0 * same / n))
    if kinds_count:
        print("불일치 항목:", ", ".join("%s %d" % kv for kv in sorted(kinds_count.items())))
    seen = set()
    shown = 0
    for case in fails[:30]:
        small = shrink(binary, impl, case)
        a, b = run(binary, small), run(impl, small)
        kinds = differs(a, b)
        sig = (tuple(kinds), a["stdout"][-200:], b["stdout"][-200:], a["stderr"], b["stderr"])
        if sig in seen:
            continue
        seen.add(sig)
        shown += 1
        print("\n반례 %d (불일치: %s)" % (shown, ", ".join(kinds)))
        show(small, a, b, kinds)
        if keep:
            d = keep / ("case%02d" % shown)
            d.mkdir(parents=True, exist_ok=True)
            (d / "args.txt").write_text(" ".join(build_files(small, d)) + "\n", encoding="utf-8")
        if shown >= 8:
            break
    return 0 if same == n and not fixed_bad else 1


if __name__ == "__main__":
    sys.exit(main())
