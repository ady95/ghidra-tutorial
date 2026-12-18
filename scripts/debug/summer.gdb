# 부록B: wbill의 여름 요금 규칙(Ghidra 주소 0x101b45~0x101b5e)을 실행으로 확인한다
# 사용: gdb -q -batch -x scripts/debug/summer.gdb --args <wbill> bill <고객 파일> <검침 파일> <청구월>
set pagination off
set confirm off
starti
python
# 실제 적재 주소(PIE base)를 찾아 $base에 넣는다. Ghidra 주소 = 0x100000 + 파일 기준 오프셋
for line in gdb.execute("info proc mappings", to_string=True).splitlines():
    f = line.split()
    if f and f[-1].endswith("/wbill"):
        gdb.execute("set $base = " + f[0])
        break
end
printf "PIE base = 0x%lx\n", $base
dprintf *($base + 0x1b45), "0x101b45  month(EDX) = %d\n", $edx
dprintf *($base + 0x1b5e), "0x101b5e  limit(EAX) = %d\n", $eax
continue
