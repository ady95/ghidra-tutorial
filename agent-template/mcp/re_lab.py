"""re-lab: MCP server (stdio) for a reverse-engineering analysis agent.

Tools
  run_cases        run a bins/ target on a table of inputs and compare with predictions
  check_addresses  check report evidence addresses against objdump, independently of Ghidra

Workspace root: $RE_LAB_ROOT, or the current directory. Only regular files under
<root>/bins/ are accepted as targets.

Run:  ~/venvs/mcp/bin/python re_lab.py
"""

from __future__ import annotations

import bisect
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from typing import Annotated, Any

import anyio
from pydantic import BaseModel, ConfigDict, Field

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

ROOT = os.path.realpath(os.environ.get("RE_LAB_ROOT") or os.getcwd())
BINS = os.path.join(ROOT, "bins")

MAX_CASES = 50
MAX_ADDRESSES = 200
MAX_ARGS = 256
MAX_ARG_BYTES = 64 * 1024
RUN_TIMEOUT_S = 5.0
STDOUT_LIMIT = 64 * 1024
STDERR_LIMIT = 4 * 1024
MAX_BINARY_BYTES = 512 * 1024 * 1024
OBJDUMP_TIMEOUT_S = 120.0
CHILD_ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C"}

SANDBOX_FAIL_MARK = b"re-lab: sandbox setup failed:"

# Runs inside `unshare -rnm` (new user, network and mount namespaces). It bind-mounts
# the workspace root read-only (and every mount below it), then execs the target.
# Any failure aborts before the target runs (fail closed).
_SANDBOX_STUB = r"""
import ctypes, os, sys
MS_RDONLY, MS_NOSUID, MS_NODEV, MS_NOEXEC = 1, 2, 4, 8
MS_REMOUNT, MS_NOATIME, MS_NODIRATIME, MS_BIND, MS_REC = 32, 1024, 2048, 4096, 16384
MS_RELATIME = 1 << 21
ST_TO_MS = {1: MS_RDONLY, 2: MS_NOSUID, 4: MS_NODEV, 8: MS_NOEXEC,
            1024: MS_NOATIME, 2048: MS_NODIRATIME, 4096: MS_RELATIME}
try:
    root, target, argv = sys.argv[1], sys.argv[2], sys.argv[2:]
    libc = ctypes.CDLL(None, use_errno=True)
    def mount(src, tgt, flags):
        if libc.mount(src, tgt.encode(), None, flags, None) != 0:
            e = ctypes.get_errno()
            raise OSError(e, os.strerror(e), tgt)
    mount(root.encode(), root, MS_BIND | MS_REC)
    def unescape(s):
        return s.encode().decode("unicode_escape").encode("latin-1").decode()
    points = []
    with open("/proc/self/mountinfo") as f:
        for line in f:
            mp = unescape(line.split()[4])
            if mp == root or mp.startswith(root.rstrip("/") + "/"):
                points.append(mp)
    if root not in points:
        raise RuntimeError("bind mount of workspace root not visible")
    for mp in points:
        locked = 0
        st_flags = os.statvfs(mp).f_flag
        for st_bit, ms_bit in ST_TO_MS.items():
            if st_flags & st_bit:
                locked |= ms_bit
        mount(None, mp, MS_REMOUNT | MS_BIND | MS_RDONLY | locked)
        if not os.statvfs(mp).f_flag & 1:
            raise RuntimeError("remount did not take effect: " + mp)
except BaseException as e:
    os.write(2, b"re-lab: sandbox setup failed: " + repr(e).encode() + b"\n")
    os._exit(125)
# Python's C-locale coercion (PEP 538) adds LC_CTYPE; pass on only what we were given.
os.execve(target, argv, {k: os.environ[k] for k in ("PATH", "LANG") if k in os.environ})
"""

mcp = MCPServer(
    "re-lab",
    instructions=(
        "Tools for checking reverse-engineering hypotheses about binaries in the "
        "workspace bins/ directory: run_cases executes a target on test inputs; "
        "check_addresses verifies Ghidra addresses with objdump."
    ),
)


# ---------------------------------------------------------------- binary selection


def _open_target(binary: str) -> tuple[int, str]:
    """Open a regular file under bins/ and return (fd, real path).

    The check is made on the opened file itself (/proc/self/fd), so a symlink swapped
    in after the path check cannot redirect what is copied or read.
    """
    if not isinstance(binary, str) or not binary or "\x00" in binary:
        raise ToolError("binary must be a non-empty path relative to bins/")
    rel = binary[len("bins/"):] if binary.startswith("bins/") else binary
    bins_real = os.path.realpath(BINS)
    resolved = os.path.realpath(os.path.join(bins_real, rel))
    if os.path.commonpath([bins_real, resolved]) != bins_real or resolved == bins_real:
        raise ToolError(f"rejected: {binary!r} resolves outside bins/")
    try:
        fd = os.open(resolved, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as e:
        raise ToolError(f"cannot open {binary!r}: {e.strerror}") from None
    try:
        actual = os.readlink(f"/proc/self/fd/{fd}")
        st = os.fstat(fd)
        if os.path.commonpath([bins_real, actual]) != bins_real:
            raise ToolError(f"rejected: {binary!r} resolves outside bins/")
        if not stat.S_ISREG(st.st_mode):
            raise ToolError(f"rejected: {binary!r} is not a regular file")
        if st.st_size > MAX_BINARY_BYTES:
            raise ToolError(f"rejected: {binary!r} is larger than {MAX_BINARY_BYTES} bytes")
    except BaseException:
        os.close(fd)
        raise
    return fd, actual


def _copy_target(binary: str, dest_dir: str) -> tuple[str, str]:
    """Copy the selected target into dest_dir; return (copy path, source real path)."""
    fd, actual = _open_target(binary)
    dest = os.path.join(dest_dir, os.path.basename(actual))
    try:
        with os.fdopen(fd, "rb") as src, open(dest, "xb") as out:
            shutil.copyfileobj(src, out)
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
    os.chmod(dest, 0o700)
    return dest, actual


def _rel(path: str) -> str:
    return os.path.relpath(path, ROOT)


# ---------------------------------------------------------------- run_cases


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    args: list[str] = Field(default_factory=list, description="argv[1:] for the target")
    expect_stdout: str | None = Field(
        default=None,
        description="Exact expected stdout (UTF-8, byte-for-byte, trailing newline "
        "included). Omit or null to skip the check; \"\" means 'expect no output'.",
    )
    expect_exit: int | None = Field(
        default=None, description="Expected exit status. Omit or null to skip the check."
    )


def _drain(pipe, limit: int, sink: dict) -> None:
    """Keep the first `limit` bytes; keep reading (and discarding) so the child never blocks."""
    kept = bytearray()
    total = 0
    while True:
        chunk = pipe.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if len(kept) < limit:
            kept += chunk[: limit - len(kept)]
    sink["data"] = bytes(kept)
    sink["truncated"] = total > limit


def _run_one(exe: str, workdir: str, args: list[str]) -> dict[str, Any]:
    cmd = ["unshare", "-rnm", "--", sys.executable, "-I", "-c", _SANDBOX_STUB, ROOT, exe, *args]
    proc = subprocess.Popen(
        cmd,
        cwd=workdir,
        env=CHILD_ENV,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        close_fds=True,
    )
    out: dict = {}
    err: dict = {}
    readers = [
        threading.Thread(target=_drain, args=(proc.stdout, STDOUT_LIMIT, out), daemon=True),
        threading.Thread(target=_drain, args=(proc.stderr, STDERR_LIMIT, err), daemon=True),
    ]
    for t in readers:
        t.start()
    timed_out = False
    try:
        proc.wait(timeout=RUN_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        timed_out = True
    # Kill the whole process group either way, so leftover children cannot linger.
    try:
        os.killpg(proc.pid, 9)
    except ProcessLookupError:
        pass
    proc.wait()
    for t in readers:
        t.join(timeout=2)
    for p in (proc.stdout, proc.stderr):
        p.close()
    return {
        "returncode": proc.returncode,
        "timed_out": timed_out,
        "stdout": out.get("data", b""),
        "stdout_truncated": out.get("truncated", False),
        "stderr": err.get("data", b""),
    }


def _run_cases_sync(binary: str, cases: list[Case]) -> dict[str, Any]:
    if len(cases) > MAX_CASES:
        raise ToolError(f"at most {MAX_CASES} cases per call")
    for i, c in enumerate(cases):
        if len(c.args) > MAX_ARGS:
            raise ToolError(f"case {i}: at most {MAX_ARGS} args")
        for a in c.args:
            if "\x00" in a or len(a.encode()) > MAX_ARG_BYTES:
                raise ToolError(f"case {i}: args must not contain NUL or exceed {MAX_ARG_BYTES} bytes")
    if shutil.which("unshare", path=CHILD_ENV["PATH"]) is None:
        raise ToolError("unshare(1) not found; refusing to run without network isolation")

    results = []
    passed = 0
    source = None
    for i, case in enumerate(cases):
        workdir = tempfile.mkdtemp(prefix="re-lab-run-")
        try:
            wreal = os.path.realpath(workdir)
            if os.path.commonpath([ROOT, wreal]) == ROOT:
                raise ToolError("temporary directory lies inside the workspace; set TMPDIR elsewhere")
            exe, source = _copy_target(binary, workdir)
            r = _run_one(exe, workdir, case.args)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

        sandbox_error = r["returncode"] == 125 and r["stderr"].startswith(SANDBOX_FAIL_MARK)
        exit_code = None if (r["timed_out"] or sandbox_error) else r["returncode"]
        # Negative return codes mean "killed by signal N" (subprocess convention).
        signal = -exit_code if exit_code is not None and exit_code < 0 else None

        stdout_match = None
        if case.expect_stdout is not None:
            stdout_match = (
                not r["stdout_truncated"]
                and not sandbox_error
                and r["stdout"] == case.expect_stdout.encode()
            )
        exit_match = None
        if case.expect_exit is not None:
            exit_match = exit_code is not None and exit_code == case.expect_exit

        ok = (
            not r["timed_out"]
            and not sandbox_error
            and stdout_match is not False
            and exit_match is not False
        )
        passed += ok
        results.append(
            {
                "index": i,
                "args": case.args,
                "exit": exit_code,
                "signal": signal,
                "timed_out": r["timed_out"],
                "sandbox_error": r["stderr"].decode("utf-8", "replace").strip() if sandbox_error else None,
                "stdout": r["stdout"].decode("utf-8", "replace"),
                "stdout_truncated": r["stdout_truncated"],
                "stderr": r["stderr"].decode("utf-8", "replace") if not sandbox_error else "",
                "stdout_match": stdout_match,
                "exit_match": exit_match,
                "passed": ok,
            }
        )
    return {
        "binary": _rel(source) if source else binary,
        "total": len(cases),
        "passed": passed,
        "cases": results,
    }


@mcp.tool()
async def run_cases(binary: str, cases: Annotated[list[Case], Field(max_length=MAX_CASES)]) -> dict[str, Any]:
    """Run a target from bins/ on a table of test inputs and compare with predictions.

    binary: path relative to bins/ (e.g. "settle" or "bins/settle").
    cases:  up to 50 items {"args": [...], "expect_stdout": "...", "expect_exit": 0}.
            expect_stdout / expect_exit may be omitted (null) to skip that check;
            expect_stdout "" means the target must print nothing.

    Returns per case: args, exit (null on timeout), signal, timed_out, stdout
    (first 64 KiB, invalid UTF-8 replaced), stdout_truncated, stderr (first 4 KiB),
    stdout_match / exit_match (true/false, or null when not checked), passed;
    plus total and passed counts.

    GUARANTEES
    - Only regular files whose real path (after resolving ../ and symlinks, checked on
      the opened file) lies under <workspace>/bins/ are accepted; others are rejected.
    - Each case runs a fresh copy of the target in a new temporary directory (its cwd),
      deleted afterwards. The original file in bins/ is never executed.
    - No shell: argv is passed directly. Environment is only PATH and LANG=C; stdin is
      /dev/null.
    - Network: runs via `unshare -rn` in a new, empty network namespace (loopback only,
      down). Mount namespace: the whole workspace tree is remounted read-only before
      the target starts; if that cannot be done, the target is not run (sandbox_error).
    - Wall-clock limit 5 s per case; on timeout or completion the whole process group
      is killed. Only the first 64 KiB of stdout is kept (the rest is drained).
    - stdout_match is an exact byte comparison of UTF-8 encoded expect_stdout with the
      raw stdout; a truncated stdout never matches. A case passes when it did not time
      out and every requested check matched.

    NOT GUARANTEED
    - Not a full sandbox: the target runs as the calling user (uid 0 only inside the
      user namespace). Files outside the workspace (home directory, /tmp, ...) remain
      writable, and other local IPC (e.g. abstract UNIX sockets, shared memory) is not
      isolated. Do not run untrusted malware with this tool.
    - No CPU, memory, file-size or process-count limits beyond the 5 s wall clock.
      Children that leave the process group (setsid) may survive the kill.
    - Determinism: time, randomness, PIDs and the temp path (argv[0] / cwd) differ
      between runs; the target sees argv[0] as an absolute temp path, not "bins/...".
    - Programs that need network, a TTY, extra environment variables or files next to
      the binary will behave differently than in normal use.
    """
    return await anyio.to_thread.run_sync(_run_cases_sync, binary, cases)


# ---------------------------------------------------------------- check_addresses

ET_EXEC, ET_DYN = 2, 3
EM_386, EM_X86_64 = 3, 62
_ADDR_RE = re.compile(r"^(?:ram:)?(?:0x)?([0-9a-fA-F]{1,16})$")
_INSN_RE = re.compile(r"^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} ?)+)\s*(?:\t(.*))?$")
_SECTION_RE = re.compile(r"^Disassembly of section (.+):$")


def _elf_info(path: str) -> dict[str, Any]:
    with open(path, "rb") as f:
        h = f.read(20)
    if len(h) < 20 or h[:4] != b"\x7fELF":
        raise ToolError("not an ELF file; check_addresses supports ELF only")
    ei_class, ei_data = h[4], h[5]
    if ei_class not in (1, 2) or ei_data not in (1, 2):
        raise ToolError("malformed ELF identification bytes")
    order = "little" if ei_data == 1 else "big"
    e_type = int.from_bytes(h[16:18], order)
    e_machine = int.from_bytes(h[18:20], order)
    if e_type not in (ET_EXEC, ET_DYN):
        raise ToolError(f"unsupported ELF type {e_type} (only ET_EXEC and ET_DYN)")
    pie = e_type == ET_DYN
    # Ghidra's default image base for position-independent ELF images.
    bias = (0x100000 if ei_class == 2 else 0x10000) if pie else 0
    return {"bits": 64 if ei_class == 2 else 32, "pie": pie, "bias": bias, "machine": e_machine}


def _sections(path: str) -> list[dict[str, Any]]:
    proc = subprocess.run(
        ["objdump", "-h", "-w", path],
        env=CHILD_ENV, capture_output=True, timeout=OBJDUMP_TIMEOUT_S, check=False,
    )
    if proc.returncode != 0:
        raise ToolError("objdump -h failed: " + proc.stderr.decode("utf-8", "replace")[:500])
    out = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split()
        # Idx Name Size VMA LMA FileOff Algn Flags
        if len(parts) >= 8 and parts[0].isdigit():
            flags = " ".join(parts[7:]).replace(",", " ").split()
            if "ALLOC" not in flags:
                continue
            out.append(
                {
                    "name": parts[1],
                    "vma": int(parts[3], 16),
                    "size": int(parts[2], 16),
                    "contents": "CONTENTS" in flags,
                    "code": "CODE" in flags,
                }
            )
    return out


def _section_for(sections: list[dict[str, Any]], vma: int) -> dict[str, Any] | None:
    hits = [s for s in sections if s["vma"] <= vma < s["vma"] + s["size"]]
    if not hits:
        return None
    # Prefer sections with file contents (e.g. .init_array over an overlapping .tbss).
    hits.sort(key=lambda s: not s["contents"])
    return hits[0]


def _check_addresses_sync(binary: str, addresses: list[str]) -> dict[str, Any]:
    if len(addresses) > MAX_ADDRESSES:
        raise ToolError(f"at most {MAX_ADDRESSES} addresses per call")
    if shutil.which("objdump", path=CHILD_ENV["PATH"]) is None:
        raise ToolError("objdump (binutils) not found")

    workdir = tempfile.mkdtemp(prefix="re-lab-objdump-")
    try:
        path, source = _copy_target(binary, workdir)
        info = _elf_info(path)
        sections = _sections(path)

        entries: list[dict[str, Any]] = []
        targets: list[tuple[int, int]] = []  # (file vma, entry index)
        for a in addresses:
            e: dict[str, Any] = {"input": a}
            entries.append(e)
            m = _ADDR_RE.match(a.strip()) if isinstance(a, str) else None
            if not m:
                e["error"] = "unparseable address (expected hex like 0x101238)"
                continue
            vma = int(m.group(1), 16) - info["bias"]
            if vma < 0:
                e["error"] = f"below the Ghidra image base 0x{info['bias']:x}"
                continue
            e["file_vma"] = f"0x{vma:x}"
            sec = _section_for(sections, vma)
            e["section"] = sec["name"] if sec else None
            e["in_code_section"] = bool(sec and sec["code"])
            e["is_instruction_start"] = None
            e["instruction"] = None
            if sec is None:
                e["note"] = "not inside any allocated section"
            elif not sec["code"]:
                e["note"] = "not in an executable section; objdump -d does not disassemble it"
            else:
                targets.append((vma, len(entries) - 1))
        targets.sort()
        keys = [t[0] for t in targets]

        syntax = "intel" if info["machine"] in (EM_386, EM_X86_64) else "default"
        cmd = ["objdump", "-d", "-w", "-z"]
        if syntax == "intel":
            cmd += ["-M", "intel"]
        cmd.append(path)
        if targets:
            proc = subprocess.Popen(
                cmd, env=CHILD_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=workdir, start_new_session=True,
            )
            err: dict = {}
            et = threading.Thread(target=_drain, args=(proc.stderr, STDERR_LIMIT, err), daemon=True)
            et.start()
            timer = threading.Timer(OBJDUMP_TIMEOUT_S, lambda: proc.kill())
            timer.start()
            section = None
            try:
                for raw in proc.stdout:
                    line = raw.decode("utf-8", "replace").rstrip("\n")
                    sm = _SECTION_RE.match(line)
                    if sm:
                        section = sm.group(1)
                        continue
                    im = _INSN_RE.match(line)
                    if not im:
                        continue
                    start = int(im.group(1), 16)
                    nbytes = len(im.group(2).split())
                    lo = bisect.bisect_left(keys, start)
                    hi = bisect.bisect_left(keys, start + nbytes)
                    for k in range(lo, hi):
                        vma, idx = targets[k]
                        e = entries[idx]
                        e["is_instruction_start"] = vma == start
                        e["instruction"] = {
                            "address": f"0x{start + info['bias']:x}",
                            "file_vma": f"0x{start:x}",
                            "section": section,
                            "bytes": im.group(2).strip(),
                            "length": nbytes,
                            "text": (im.group(3) or "").strip(),
                        }
                        if vma != start:
                            e["offset_into_instruction"] = vma - start
            finally:
                timer.cancel()
                proc.stdout.close()
                proc.wait()
                et.join(timeout=2)
            if proc.returncode != 0:
                raise ToolError(
                    "objdump -d failed or timed out: " + err.get("data", b"").decode("utf-8", "replace")[:500]
                )
            for _, idx in targets:
                if entries[idx]["instruction"] is None:
                    entries[idx]["note"] = "objdump produced no instruction covering this address"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    return {
        "binary": _rel(source),
        "elf_bits": info["bits"],
        "pie": info["pie"],
        "ghidra_image_base_assumed": f"0x{info['bias']:x}",
        "disassembler": "objdump -d -w -z" + (" -M intel" if syntax == "intel" else ""),
        "addresses": entries,
    }


@mcp.tool()
async def check_addresses(
    binary: str, addresses: Annotated[list[str], Field(max_length=MAX_ADDRESSES)]
) -> dict[str, Any]:
    """Check evidence addresses from a report against objdump, independently of Ghidra.

    binary:    path relative to bins/ (same restriction as run_cases).
    addresses: up to 200 hex strings in Ghidra's address space ("0x101238", "101238"
               or "ram:00101238").

    Address translation: the ELF header is read directly. For ET_DYN (PIE) images the
    Ghidra default image base (0x100000 for ELF64, 0x10000 for ELF32) is subtracted to
    get the file VMA; ET_EXEC addresses are used unchanged. Other ELF types and non-ELF
    files are rejected.

    Returns per address: input, file_vma, section (allocated section containing it, or
    null), in_code_section, is_instruction_start, instruction {address (Ghidra space),
    file_vma, bytes, length, text}, offset_into_instruction when the address is inside
    an instruction, and note/error when something could not be determined.

    GUARANTEES
    - Same bins/ real-path restriction as run_cases; objdump reads a temporary copy.
      The target is never executed.
    - Facts come from GNU objdump's own section table and a single full linear-sweep
      disassembly (-d -w -z, Intel syntax on x86) of all executable sections; no Ghidra
      data is used. Instruction text is objdump's, not Ghidra's.
    - is_instruction_start is true/false only for addresses in executable sections;
      for data sections and unmapped addresses it is null, with a note.

    NOT GUARANTEED
    - "Instruction start" means "start of an instruction in objdump's linear sweep".
      Linear sweep can desynchronize on data embedded in code, padding or deliberately
      overlapping instructions, so a false result can mean the sweep is misaligned at
      that point rather than that the report is wrong (and vice versa). Treat a
      disagreement as a prompt to look closer, not as proof.
    - The Ghidra image base is assumed to be the default; if the Ghidra project was
      rebased, the translation is wrong. Mnemonic/operand spelling differs from Ghidra's.
    - Only ELF is supported. Code outside sections (section-less or stripped section
      headers) is not disassembled.
    """
    return await anyio.to_thread.run_sync(_check_addresses_sync, binary, addresses)


if __name__ == "__main__":
    mcp.run("stdio")
