#!/usr/bin/env python3
"""보고서의 [관찰]/[추론]/[미확인] 주장을 세고, 기계로 잡을 수 있는 이상을 표시한다.

- 주소 없음: [관찰]·[추론]인데 0x 주소가 없는 주장
- 추측 어미: [관찰]인데 "보입니다", "수 있습니다" 같은 추측 표현이 들어간 주장
- 태그 충돌: 한 주장 안에 다른 태그 이름이 다시 나오는 경우
사용법: python3 tag_check.py <report.md>...
"""
import re
import sys

GUESS = re.compile(r"보입니다|것 같|수 있습니다|추정|아마|듯합니다|가능성")
TAG = re.compile(r"\[(관찰|추론|미확인)\]")


def claims(text):
    for line in text.splitlines():
        tags = TAG.findall(line)
        if not tags:
            continue
        if re.match(r"\s*(- )?(\*\*)?(태그|표기|근거 표기)", line):
            continue  # 범례 줄
        yield tags[0], line


def main():
    for path in sys.argv[1:]:
        text = open(path, encoding="utf-8").read()
        cnt = {"관찰": 0, "추론": 0, "미확인": 0}
        noaddr, guess, clash = [], [], []
        for tag, line in claims(text):
            cnt[tag] += 1
            body = TAG.sub("", line, count=1)
            if tag != "미확인" and not re.search(r"0x[0-9a-fA-F]+", line):
                noaddr.append(line.strip()[:70])
            if tag == "관찰" and GUESS.search(body):
                guess.append(line.strip()[:90])
            other = [t for t in ("관찰", "추론", "미확인") if t != tag and (f"[{t}]" in body or f"{t}입니다" in body)]
            if other:
                clash.append(line.strip()[:90])
        total = sum(cnt.values())
        print(f"{path.split('/')[-1]}: 주장 {total} {cnt} 주소없음 {len(noaddr)} 추측어미관찰 {len(guess)} 태그충돌 {len(clash)}")
        for g in guess:
            print("  추측어미: " + g)
        for c in clash:
            print("  태그충돌: " + c)
        for n in noaddr:
            print("  주소없음: " + n)


if __name__ == "__main__":
    main()
