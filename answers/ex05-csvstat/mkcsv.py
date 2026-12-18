#!/usr/bin/env python3
"""5단계 csvstat 샘플 CSV 생성기 (가상 데이터). 사용: mkcsv.py <출력 폴더>"""
import os
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)

# 가상의 동네 빵집 2주 판매 기록: 날짜, 품목, 판매 수량, 단가, 할인액
items = ["bread", "bagel", "muffin", "scone"]
rows = ["date,item,qty,price,discount"]
for d in range(14):
    for i, item in enumerate(items):
        qty = (d * 7 + i * 13) % 23 + 2
        price = [3200, 2500, 2800, 3000][i]
        disc = -500 if (d + i) % 5 == 0 else 0
        rows.append(f"2026-11-{d + 1:02d},{item},{qty},{price},{disc}")
rows.insert(9, "2026-11-03,croissant,7")          # 열이 모자라 건너뛰는 줄
with open(os.path.join(out, "bakery.csv"), "w", newline="\n") as f:
    f.write("\n".join(rows) + "\n")

small = "id,score\n1,70\n2,85\n3,85\n4,90\n"
with open(os.path.join(out, "scores.csv"), "w", newline="\n") as f:
    f.write(small)
