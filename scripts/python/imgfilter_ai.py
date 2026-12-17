#!/usr/bin/env python3
# 23장: Claude Code(Claude Opus 5.5)가 REA로 imgfilter를 분석하고 답변에 담은 재구현 코드. 원문 그대로 저장했다.
"""imgfilter 재구현 (Python 3 표준 라이브러리만 사용)."""
import os
import sys

C_SPACE = b" \t\n\v\f\r"                 # C 로케일 isspace (원본은 setlocale을 import하지 않음)
LONG_MIN, LONG_MAX = -(1 << 63), (1 << 63) - 1


def to_int32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def parse_long(buf, pos):
    """glibc strtol(base 10): 공백 건너뛰기, 부호, 숫자, long 범위 포화. (값|None, 끝 위치)"""
    n = len(buf)
    while pos < n and buf[pos] in C_SPACE:
        pos += 1
    p, neg = pos, False
    if p < n and buf[p] in b"+-":
        neg = buf[p] == 0x2D
        p += 1
    q = p
    while q < n and 0x30 <= buf[q] <= 0x39:
        q += 1
    if q == p:
        return None, pos
    v = -int(buf[p:q]) if neg else int(buf[p:q])
    return max(LONG_MIN, min(LONG_MAX, v)), q


def atoi(arg):
    v, _ = parse_long(arg, 0)
    return to_int32(v if v is not None else 0)


def scan_header(data):
    """fscanf("%2s %d %d %d") 흉내. 4개 모두 변환되면 (magic, [w,h,maxval], 위치), 아니면 None."""
    n, pos = len(data), 0
    while pos < n and data[pos] in C_SPACE:
        pos += 1
    if pos >= n:
        return None
    end = pos
    while end < n and end - pos < 2 and data[end] not in C_SPACE:
        end += 1
    magic, pos = data[pos:end], end
    vals = []
    for _ in range(3):
        v, pos = parse_long(data, pos)
        if v is None:
            return None
        vals.append(to_int32(v))
    return magic, vals, pos


class CStdout:
    """glibc stdout 버퍼링: 터미널이면 줄 단위, 아니면 종료 시 한꺼번에 내보낸다."""

    def __init__(self):
        self.fd = sys.stdout.fileno()
        self.tty = os.isatty(self.fd)
        self.buf = bytearray()

    def write(self, b):
        self.buf += b
        if self.tty and b"\n" in b:
            self.flush()

    def flush(self):
        view = memoryview(bytes(self.buf))
        while view:
            view = view[os.write(self.fd, view):]
        self.buf.clear()


def err(msg):
    os.write(2, msg)                      # stderr는 버퍼 없음


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else v


def c_div(a, b):                          # C의 '/' : 0 방향 절삭
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def build_table(op, value):
    if op == b"bright":
        return bytes(clamp(c + value) for c in range(256))
    if op == b"contrast":
        return bytes(clamp(c_div((c - 128) * value, 100) + 128) for c in range(256))
    return bytes(255 - c for c in range(256))


def blur(w, h, src):
    dst = bytearray(src)                  # memcpy: 가장자리는 원래 값 유지
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            s = 0
            for dy in (-1, 0, 1):
                row = (y + dy) * w
                for dx in (-1, 0, 1):
                    s += src[row + x + dx]
            dst[y * w + x] = (s // 9) & 0xFF
    return bytes(dst)


def print_stats(out, px):
    out.write(b"min=%d max=%d mean=%d\n" % (min(px), max(px), sum(px) // len(px)))


def load_pgm(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except IsADirectoryError:
        data = b""                        # fopen은 디렉터리를 열고 읽기에서 실패한다
    except OSError:
        err(b"Error: cannot open %s\n" % path)
        return 2, None
    hdr = scan_header(data)
    if hdr is None or hdr[0] != b"P5" or hdr[1][2] != 255:
        err(b"Error: not a P5 PGM file\n")
        return 3, None
    _, (w, h, _), pos = hdr
    if not (1 <= w <= 4096 and 1 <= h <= 4096):
        err(b"Error: bad image size\n")
        return 3, None
    pos = min(pos + 1, len(data))         # fgetc 1바이트
    px = data[pos:pos + w * h]
    if len(px) != w * h:
        err(b"Error: pixel data too short\n")
        return 3, None
    return 0, (w, h, px)


def save_pgm(path, w, h, px):
    try:
        f = open(path, "wb")
    except OSError:
        err(b"Error: cannot write %s\n" % path)
        return 2
    try:                                  # 원본은 fwrite/fclose 결과를 검사하지 않는다
        f.write(b"P5\n%d %d\n255\n" % (w, h))
        f.write(px)
    except OSError:
        pass
    try:
        f.close()
    except OSError:
        pass
    return 0


def run(argv, out):
    if len(argv) < 4:
        err(b"Usage: %s <in.pgm> <out.pgm> bright N|contrast P|invert|blur\n" % argv[0])
        return 1
    op, value = argv[3], 0
    if op in (b"bright", b"contrast"):
        if len(argv) < 5:
            err(b"Error: %s needs a value\n" % op)
            return 1
        value = atoi(argv[4])
        if (op == b"bright" and not -255 <= value <= 255) or \
           (op == b"contrast" and not 0 <= value <= 400):
            err(b"Error: value out of range\n")
            return 1
    elif op not in (b"invert", b"blur"):
        err(b"Error: unknown operation %s\n" % op)
        return 1

    rc, img = load_pgm(argv[1])
    if rc:
        return rc
    w, h, px = img
    out.write(b"size: %dx%d\n" % (w, h))
    out.write(b"before: ")
    print_stats(out, px)
    if op == b"blur":
        px = blur(w, h, px)
    else:
        px = bytes(px).translate(build_table(op, value))
    out.write(b"after:  ")
    print_stats(out, px)
    return save_pgm(argv[2], w, h, px)


def main():
    out = CStdout()
    try:
        return run([os.fsencode(a) for a in sys.argv], out)
    finally:
        out.flush()                       # C의 exit() 시 stdout 비우기


if __name__ == "__main__":
    sys.exit(main())
