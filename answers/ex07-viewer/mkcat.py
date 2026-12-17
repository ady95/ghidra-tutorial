#!/usr/bin/env python3
"""catview용 샘플 카탈로그 파일을 만든다 (정답 자료: 포맷을 그대로 드러낸다).

사용: python3 mkcat.py <출력 폴더>
만드는 파일
  winter.cat  기본 샘플 (data_offset 32)
  spring.cat  헤더 뒤에 예약 영역 16바이트를 둔 샘플 (data_offset 48)
상품 데이터는 모두 가상이다.
"""
import struct
import sys
from pathlib import Path

WINTER = [
    (1001, 0, 0x00, 12900, "유기농 귤 3kg"),
    (1002, 1, 0x01, 18000, "Ghidra 입문서"),
    (1003, 2, 0x02, 35000, "나무 블록 세트"),
    (1004, 3, 0x01, 12345, "겨울 담요"),
    (1005, 0, 0x03, 8900, "군고구마 1kg"),
]
SPRING = [
    (2001, 0, 0x00, 4500, "딸기잼"),
    (2002, 2, 0x01, 22000, "Kite"),
    (2003, 3, 0x00, 990, "봄 엽서"),
]


def build(title, records, reserved=0):
    data = b""
    for rid, cat, flags, price, name in records:
        nb = name.encode("utf-8")
        data += struct.pack("<IBBHI", rid, cat, flags, len(nb), price) + nb
    offset = 32 + reserved
    checksum = sum(data) & 0xFFFFFFFF
    head = struct.pack("<4sHHII16s", b"PCAT", 2, len(records), offset, checksum,
                       title.encode("ascii"))
    return head + b"\x00" * reserved + data


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "winter.cat").write_bytes(build("WINTER SALE 2026", WINTER))
    (out / "spring.cat").write_bytes(build("SPRING", SPRING, reserved=16))


if __name__ == "__main__":
    main()
