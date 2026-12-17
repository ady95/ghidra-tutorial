#!/usr/bin/env python3
"""catview 원본과 재구현 뷰어에 같은 파일을 넣어 출력과 종료 코드를 비교한다.

사용: python3 cmp_catview.py <원본 catview> <재구현 명령...>
예:   python3 cmp_catview.py ./catview python3 catview_ai.py
현재 폴더의 winter.cat, spring.cat과, winter.cat을 바꿔 만든 시험 파일(cases 폴더)을 쓴다. 22장 실습용.
"""
import shlex
import struct
import subprocess
import sys
from pathlib import Path

CASES = Path("cases")


def fix(data):
    """data_offset부터 끝까지의 바이트 합으로 체크섬을 다시 쓴다."""
    data = bytearray(data)
    off = struct.unpack_from("<I", data, 8)[0]
    struct.pack_into("<I", data, 12, sum(data[off:]) & 0xFFFFFFFF)
    return bytes(data)


def patch(data, offset, fmt, value, recalc=True):
    data = bytearray(data)
    struct.pack_into(fmt, data, offset, value)
    return fix(data) if recalc else bytes(data)


def record(rid, cat, flags, price, name):
    nb = name.encode()
    return struct.pack("<IBBHI", rid, cat, flags, len(nb), price) + nb


def header(count, title=b"TEST", offset=32):
    return struct.pack("<4sHHII16s", b"PCAT", 2, count, offset, 0, title)


def make_cases():
    CASES.mkdir(exist_ok=True)
    w = Path("winter.cat").read_bytes()
    files = {
        "winter": w,
        "spring": Path("spring.cat").read_bytes(),
        "bad_magic": b"X" + w[1:],
        "version3": patch(w, 4, "<H", 3),
        "bad_checksum": patch(w, 12, "<I", 0x3BDD, recalc=False),
        "short_header": w[:20],
        "empty": b"",
        "count0": fix(header(0)),
        "count6": patch(w, 6, "<H", 6),
        "trunc_name": fix(w[:-3]),
        "name_len0": patch(w, 0x26, "<H", 0),
        "name_len65": patch(w, 0x26, "<H", 65),
        "category7": patch(w, 0x24, "<B", 7),
        "title_nul": patch(w, 0x12, "<B", 0),
        "trailing": w + b"XYZ",
        "trailing_fixed": fix(w + b"XYZ"),
        "offset_eof": patch(w, 8, "<I", 1000),
        "wrap": fix(header(2) + record(1, 0, 0, 0xFFFFFFFF, "A")
                    + record(2, 0, 0, 2, "B")),
    }
    for name, data in files.items():
        (CASES / f"{name}.cat").write_bytes(data)
    args = [[str(CASES / f"{n}.cat")] for n in files]
    return args + [[str(CASES)], [str(CASES / "none.cat")], [], ["a", "b"]]


def run(cmd, args):
    p = subprocess.run(cmd + args, capture_output=True)
    return p.stdout, p.returncode


def main():
    orig = [sys.argv[1]]
    mine = shlex.split(" ".join(sys.argv[2:]))
    same = 0
    cases = make_cases()
    for args in cases:
        a, b = run(orig, args), run(mine, args)
        label = " ".join(args) or "(인자 없음)"
        if a == b:
            same += 1
            print(f"같음  {label:28} 종료 {a[1]}")
        else:
            print(f"다름  {label:28} 원본={a!r}")
            print(f"      {'':28} 재구현={b!r}")
    print(f"{same}/{len(cases)} 같음")


if __name__ == "__main__":
    main()
