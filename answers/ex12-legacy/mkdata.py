#!/usr/bin/env python3
"""wbill 샘플 데이터 생성 (32장). 모든 고객 정보는 가상이다.

사용: python3 mkdata.py <출력 폴더>
  customers.dat        고객 파일(버전 3, 2026-10-31 기준)
  readings-202611.txt  2026년 11월 검침 파일
"""
import struct
import sys
from pathlib import Path

HEADER = struct.Struct("<4sHHII")          # 16바이트
RECORD = struct.Struct("<I20sBBBBIiHHII")  # 48바이트
KEY = 0x5A5A5A5A

W, M, A, X = 0x01, 0x02, 0x04, 0x80

# id, 이름, 업종(1 가정 2 일반 3 욕탕), 구경, 표시, 세대수, 지난 검침, 체납액, 체납 개월, 지난달 청구액
CUSTOMERS = [
    (10010001, "KIM HANA",         1, 15, 0,     1, 1203,      0, 0, 21740),
    (10010002, "GARAM VILLA",      1, 25, A,     8, 5410,      0, 0, 398200),
    (10010003, "LEE JUNHO",        1, 15, M,     1,  877,      0, 0, 29870),
    (10010004, "PARK SORA",        1, 15, W,     1, 2290,  12000, 1, 8210),
    (10010005, "CHOI MINJAE",      1, 20, A,     1, 9981,      0, 0, 19880),
    (10010006, "JUNG YEJIN",       1, 15, 0,     1, 4410,  58300, 3, 18860),
    (10010007, "HAN DOYUN",        1, 15, A,     1, 3120,  -5000, 0, 15620),
    (10010008, "OH SEOYEON",       1, 15, 0,     1, 6020,      0, 0, 14980),
    (10010009, "SAEBYEOK BAKERY",  2, 25, A,     0, 7340,      0, 0, 288400),
    (10010010, "NURI LAUNDRY",     2, 40, 0,     0, 1550,  210000, 2, 1650300),
    (10010011, "HANUL BATH",       3, 50, 0,     0,  380,      0, 0, 2410500),
    (10010012, "YOON JIHO",        1, 15, X,     1, 2105,      0, 0, 0),
    (10010013, "KANG MIRAE",       1, 15, M | W, 1, 1540,      0, 0, 12800),
    (10010014, "SEO TAEYANG",      1, 15, 0,     1, 7120,      0, 0, 16200),
    (10010015, "MOON GAEUL",       1, 15, 0,     1, 3388,      0, 0, 17430),
]

READINGS = """\
# 2026-11 meter readings (route 3)
10010001 1221
10010002 5772
10010003 0911
10010004 2301
10010005 0012
10010006 4427
10010007 3133
10010008 5990
10010009 7512
10010010 2410
10010011 2240
10010013 1561
10010014 7151
10010014 7159
10010099 0040
10010008 6031
"""


def build(records, version=3, created=20261031):
    body = b"".join(
        RECORD.pack(cid, name.encode("ascii"), typ, meter, flags, hh, prev, arr, mon, 0, last, 0)
        for cid, name, typ, meter, flags, hh, prev, arr, mon, last in records)
    checksum = (sum(body) & 0xFFFFFFFF) ^ KEY
    return HEADER.pack(b"WBC1", version, len(records), created, checksum) + body


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    (out / "customers.dat").write_bytes(build(CUSTOMERS))
    (out / "readings-202611.txt").write_text(READINGS, encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
