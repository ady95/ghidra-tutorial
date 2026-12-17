"""23장 비교용: 헥스 덤프와 디컴파일 결과를 훑어보고 바로 짠 단순 재구현. 원본과 다른 곳이 여러 군데 있다."""
import sys


def stats(px):
    return "min=%d max=%d mean=%d" % (min(px), max(px), sum(px) // len(px))


def main():
    if len(sys.argv) < 4:
        print("Usage: %s <in.pgm> <out.pgm> bright N|contrast P|invert|blur" % sys.argv[0], file=sys.stderr)
        return 1
    src, dst, op = sys.argv[1:4]
    arg = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    data = open(src, "rb").read()
    magic, w, h, maxval, rest = data.split(maxsplit=4)
    w, h = int(w), int(h)
    px = bytearray(rest[:w * h])
    print("size: %dx%d" % (w, h))
    print("before: " + stats(px))
    if op == "blur":
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                s = sum(px[(y + dy) * w + x + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
                px[y * w + x] = s // 9
    else:
        for i, v in enumerate(px):
            if op == "bright":
                v = v + arg
            elif op == "contrast":
                v = (v - 128) * arg // 100 + 128
            else:
                v = 255 - v
            px[i] = max(0, min(255, v))
    print("after:  " + stats(px))
    with open(dst, "wb") as f:
        f.write(b"P5\n%d %d\n255\n" % (w, h) + px)
    return 0


if __name__ == "__main__":
    sys.exit(main())
