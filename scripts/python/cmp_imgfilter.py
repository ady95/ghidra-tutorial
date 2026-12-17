#!/usr/bin/env python3
"""imgfilter 원본과 재구현에 같은 입력을 넣어 화면 출력, 종료 코드, 출력 이미지를 비교한다.

사용: python3 cmp_imgfilter.py <원본 imgfilter> <재구현 명령...>
예:   python3 cmp_imgfilter.py ./imgfilter python3 imgfilter_ai.py
ramp.pgm과 scene.pgm이 있는 폴더에서 실행한다. 시험 파일은 cases 폴더에 만든다.
사용법 줄의 프로그램 이름(argv[0])은 비교에서 뺀다.
"""
import re
import shlex
import subprocess
import sys
from pathlib import Path

CASES = Path("cases")
OPS = [["bright", "40"], ["bright", "-60"], ["bright", "255"], ["contrast", "0"],
       ["contrast", "50"], ["contrast", "150"], ["contrast", "400"], ["invert"], ["blur"]]


def pgm(w, h, pixels, head=None):
    head = head if head is not None else b"P5\n%d %d\n255\n" % (w, h)
    return head + bytes(pixels)


def make_cases():
    CASES.mkdir(exist_ok=True)
    ramp = Path("ramp.pgm").read_bytes()
    files = {
        "one": pgm(1, 1, [77]),
        "line": pgm(5, 2, [10, 200, 30, 250, 0, 90, 60, 120, 255, 1]),
        "three": pgm(3, 3, [0, 9, 18, 27, 36, 45, 54, 63, 255]),
        "spaces": pgm(2, 2, [1, 2, 3, 4], b"P5  2\t2\r\n255\n"),
        "crlf": pgm(2, 2, [1, 2, 3, 4, 5], b"P5\n2 2\n255\r\n"),
        "glued": pgm(2, 2, [1, 2, 3, 4], b"P52 2 255\n"),
        "comment": pgm(2, 2, [1, 2, 3, 4], b"P5\n# made by hand\n2 2\n255\n"),
        "maxval15": pgm(2, 2, [1, 2, 3, 4], b"P5\n2 2\n15\n"),
        "ascii_p2": b"P2\n2 2\n255\n1 2 3 4\n",
        "short": ramp[:100],
        "extra": ramp + b"\x00\x00\x00",
        "width0": pgm(0, 2, []),
        "huge": pgm(5000, 1, [0] * 10),
    }
    for name, data in files.items():
        (CASES / f"{name}.pgm").write_bytes(data)
    cases = [[img, op] for img in ("ramp.pgm", "scene.pgm") for op in OPS]
    cases += [[f"cases/{n}.pgm", ["blur"]] for n in ("one", "line", "three")]
    cases += [[f"cases/{n}.pgm", ["invert"]] for n in files if n not in ("one", "line", "three")]
    cases += [["scene.pgm", a] for a in (["bright", "abc"], ["bright", "40px"], ["bright", "256"],
                                          ["contrast", "-1"], ["bright"], ["sharpen"])]
    cases += [["none.pgm", ["invert"]]]
    return cases


def run(cmd, img, op, out):
    out.unlink(missing_ok=True)
    p = subprocess.run(cmd + [img, str(out)] + op, capture_output=True)
    err = re.sub(rb"Usage: \S+", b"Usage: PROG", p.stderr)
    data = out.read_bytes() if out.exists() else None
    return p.stdout, err, p.returncode, data


def pixel_diff(a, b):
    if a is None or b is None or len(a) != len(b):
        return "파일 다름"
    n = sum(x != y for x, y in zip(a, b))
    return f"바이트 {n}개 다름"


def main():
    orig = [sys.argv[1]]
    mine = shlex.split(" ".join(sys.argv[2:]))
    same = 0
    cases = make_cases()
    for img, op in cases:
        a = run(orig, img, op, CASES / "out_orig.pgm")
        b = run(mine, img, op, CASES / "out_mine.pgm")
        label = f"{img} {' '.join(op)}"
        if a == b:
            same += 1
            print(f"같음  {label:30} 종료 {a[2]}")
            continue
        print(f"다름  {label:30}")
        if a[0] != b[0]:
            print(f"      화면  원본={a[0]!r}\n            재구현={b[0]!r}")
        if a[1] != b[1]:
            print(f"      오류  원본={a[1]!r}\n            재구현={b[1][-160:]!r}")
        if a[2] != b[2]:
            print(f"      종료  원본={a[2]} 재구현={b[2]}")
        if a[3] != b[3]:
            print(f"      이미지 {pixel_diff(a[3], b[3])}")
    print(f"{same}/{len(cases)} 같음")


if __name__ == "__main__":
    main()
