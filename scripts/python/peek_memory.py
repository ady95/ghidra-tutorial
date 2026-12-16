#!/usr/bin/env python3
"""실행 중인 프로그램의 메모리 지도와 전역 포인터가 가리키는 데이터를 읽는다 (10장).

프로그램을 자식 프로세스로 실행하고, 입력을 기다리는 동안 /proc/<pid>/maps와
/proc/<pid>/mem을 읽는다. 부모 프로세스라서 sudo 없이 읽을 수 있다.

사용법:
  python3 peek_memory.py <실행 파일> [--send 명령] [--global 이름] [--next 오프셋] [--find 문자열]
예:
  python3 peek_memory.py ~/ghidra-tutorial/binaries/ex06-customer/linux-x64/customer \
      --global head --next 0x20 --find HongGildong
"""
import argparse
import os
import subprocess


def read_maps(pid):
    regions = []
    with open(f"/proc/{pid}/maps") as f:
        for line in f:
            parts = line.split()
            start, end = (int(x, 16) for x in parts[0].split("-"))
            path = parts[5] if len(parts) > 5 else ""
            regions.append((start, end, parts[1], path))
    return regions


def region_of(regions, addr):
    for start, end, perm, path in regions:
        if start <= addr < end:
            return f"{os.path.basename(path) or '(익명)'} {perm}"
    return "(매핑 없음)"


def symbol_offset(binary, name):
    out = subprocess.run(["nm", binary], capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == name:
            return int(parts[0], 16), parts[1]
    raise SystemExit(f"심볼을 찾을 수 없습니다: {name}")


def wait_prompt(proc):
    data = b""
    while not data.endswith(b"> "):
        ch = proc.stdout.read(1)
        if not ch:
            break
        data += ch
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("--global", dest="glob", help="값을 읽을 전역 포인터 변수 이름")
    ap.add_argument("--next", type=lambda s: int(s, 0), help="다음 노드 포인터의 오프셋")
    ap.add_argument("--size", type=lambda s: int(s, 0), default=0x28, help="노드마다 덤프할 바이트 수")
    ap.add_argument("--find", help="힙·스택·실행 파일 영역에서 찾을 문자열")
    ap.add_argument("--send", action="append", default=[], help="관찰 전에 보낼 명령 (여러 번 지정 가능)")
    args = ap.parse_args()

    binary = os.path.abspath(args.binary)
    proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    wait_prompt(proc)                      # 프로그램이 입력을 기다리는 상태
    for cmd in args.send:
        proc.stdin.write(cmd.encode() + b"\n")
        proc.stdin.flush()
        print(wait_prompt(proc).decode(errors="replace").rstrip("> ").rstrip())
    regions = read_maps(proc.pid)

    print(f"== 메모리 지도 (pid {proc.pid}, 일부)")
    for start, end, perm, path in regions:
        name = os.path.basename(path)
        if path == binary or name in ("[heap]", "[stack]") or name.startswith("libc.so"):
            print(f"{start:016x}-{end:016x} {perm} {name}")
    base = min(s for s, e, p, path in regions if path == binary)

    with open(f"/proc/{proc.pid}/mem", "rb") as mem:
        def read(addr, n):
            mem.seek(addr)
            return mem.read(n)

        if args.glob:
            off, kind = symbol_offset(binary, args.glob)
            addr = base + off
            ptr = int.from_bytes(read(addr, 8), "little")
            print(f"\n== 전역 변수 {args.glob}: 파일 오프셋 0x{off:x} ({kind}) → 실행 주소 0x{addr:x}")
            print(f"값 0x{ptr:x} → {region_of(regions, ptr)}")
            seen = 0
            while ptr and seen < 16:
                data = read(ptr, args.size)
                print(f"\n0x{ptr:x} ({region_of(regions, ptr)})")
                for i in range(0, len(data), 16):
                    chunk = data[i:i + 16]
                    text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                    print(f"  +0x{i:02x}  {chunk.hex(' ')}  {text}")
                if args.next is None:
                    break
                ptr = int.from_bytes(data[args.next:args.next + 8], "little")
                seen += 1

        if args.find:
            needle = args.find.encode()
            print(f"\n== \"{args.find}\" 검색")
            for start, end, perm, path in regions:
                if os.path.basename(path) not in ("[heap]", "[stack]") and path != binary:
                    continue
                if "r" not in perm:
                    continue
                blob = read(start, end - start)
                pos = blob.find(needle)
                while pos != -1:
                    print(f"0x{start + pos:x} ({region_of(regions, start + pos)})")
                    pos = blob.find(needle, pos + 1)

    proc.stdin.write(b"quit\n")
    proc.stdin.close()
    proc.wait()


if __name__ == "__main__":
    main()
