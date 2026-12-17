"""23장 실습용 샘플 이미지(P5 PGM) 생성기.

사용: python3 mkpgm.py <출력 폴더>
  ramp.pgm   16x16, 왼쪽 위 0에서 오른쪽 아래 255까지 한 칸씩 커지는 값
  scene.pgm  64x48, 하늘·언덕·해·점무늬가 있는 흑백 장면 (난수 씨앗 고정)
"""
import os
import sys


def write_pgm(path, width, height, pixels):
    with open(path, "wb") as f:
        f.write(b"P5\n%d %d\n255\n" % (width, height))
        f.write(bytes(pixels))


def ramp():
    return 16, 16, [y * 16 + x for y in range(16) for x in range(16)]


def scene():
    w, h = 64, 48
    seed = 2026
    pixels = []
    for y in range(h):
        for x in range(w):
            v = 200 - y * 2                      # 위가 밝은 하늘
            if (x - 46) ** 2 + (y - 12) ** 2 <= 49:
                v = 250                          # 해
            if y > 30 + (x // 8) % 3:
                v = 70 + (x * 3) % 20            # 언덕
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            v += seed % 9 - 4                    # 작은 점무늬
            pixels.append(max(0, min(255, v)))
    return w, h, pixels


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for name, make in (("ramp.pgm", ramp), ("scene.pgm", scene)):
        w, h, px = make()
        write_pgm(os.path.join(out, name), w, h, px)


if __name__ == "__main__":
    main()
