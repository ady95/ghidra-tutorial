#!/usr/bin/env python3
"""Import a binary into a Ghidra project with PyGhidra, auto-analyze it and
export functions, strings and call relationships.

Usage: python export_analysis.py <binary> <output-dir>

Outputs (in <output-dir>):
  ghidra_project/   Ghidra project holding the analyzed program
  functions.json    one object per function
  functions.csv     same data; list columns are joined with ";"
  strings.csv       one row per (string, referencing instruction); strings
                    without a qualifying reference get one row with empty
                    reference columns
  calls.csv         one row per call instruction -> called function
  summary.json      counts

Counting rules:
  * Placeholder functions in the EXTERNAL memory block duplicate the external
    functions they thunk, so they are left out; calls that land on such a
    placeholder are attributed to the external function behind it.
  * Only strings in loaded, initialized memory blocks (present in memory at
    run time) are exported; Ghidra's synthetic EXTERNAL block is not one.
  * Auto-analysis skips strings shorter than its minimum string length (5 by
    default), e.g. fopen modes "rb". After analysis, a short string is defined
    only where an instruction operand takes its address (see
    define_referenced_strings); unreferenced short byte runs stay undefined.
    summary.json reports how many were added as strings_defined_from_references.
  * A string reference counts only when it comes from an instruction operand
    that itself encodes the string's start address (absolute address or a
    RIP-relative displacement resolving to it).
  * A call is a call instruction (call flow type, not a tail-call jump) in one
    function with a call reference to the entry of another; indirect calls
    with no resolved target are not counted. Thunks (PLT stubs, jump stubs)
    reach their target by a jump, not a call, so that link is reported in the
    thunk_target field instead.
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

DEFAULT_GHIDRA = Path.home() / "tools" / "ghidra_12.2_PUBLIC"
PROJECT_DIR_NAME = "ghidra_project"
PROJECT_NAME = "analysis"
EXTERNAL_BLOCK = "EXTERNAL"

KIND_INTERNAL = "internal"
KIND_PLT_THUNK = "plt_thunk"
KIND_EXTERNAL = "external"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--min-short-string", type=int, default=SHORT_STRING_MIN_LENGTH,
                        metavar="N",
                        help="minimum length of instruction-referenced strings defined "
                             "after auto-analysis (default: %(default)s)")
    args = parser.parse_args()
    if args.min_short_string < 1:
        parser.error("--min-short-string must be at least 1")
    return args


def start_ghidra():
    import pyghidra

    install_dir = Path(os.environ.get("GHIDRA_INSTALL_DIR", DEFAULT_GHIDRA))
    if not pyghidra.started():
        pyghidra.start(install_dir=install_dir)
    return pyghidra


def import_and_analyze(pyghidra, project, binary):
    monitor = pyghidra.task_monitor()
    program_path = "/" + binary.name

    # Re-running into the same output folder replaces the earlier import.
    existing = project.getProjectData().getFile(program_path)
    if existing is not None:
        existing.delete()

    loader = (pyghidra.program_loader()
              .project(project)
              .source(str(binary))
              .projectFolderPath("/")
              .name(binary.name))
    with loader.load() as load_results:
        load_results.save(monitor)

    return program_path


def block_name(program, address):
    block = program.getMemory().getBlock(address)
    return block.getName() if block is not None else ""


def function_kind(program, func):
    if func.isExternal():
        return KIND_EXTERNAL
    if func.isThunk() and block_name(program, func.getEntryPoint()).startswith(".plt"):
        return KIND_PLT_THUNK
    # Thunks outside the PLT (e.g. a .text stub jumping to another function)
    # have their own body, so they count as internal; see thunk_target.
    return KIND_INTERNAL


def is_external_placeholder(program, func):
    return (not func.isExternal()) and block_name(program, func.getEntryPoint()) == EXTERNAL_BLOCK


def canonical_function(program, func):
    """Map an EXTERNAL-block placeholder to the external function it stands for."""
    if func is not None and is_external_placeholder(program, func):
        target = func.getThunkedFunction(True)
        if target is not None:
            return target
    return func


def func_key(func):
    return str(func.getEntryPoint())


def collect_functions(program):
    fm = program.getFunctionManager()
    funcs = [f for f in fm.getFunctions(True) if not is_external_placeholder(program, f)]
    funcs.extend(fm.getExternalFunctions())
    return funcs


def collect_calls(program, funcs):
    """Return (call edges, unresolved call count, tail-call jump count).

    Each edge is (caller, callee, call instruction address). Only real call
    instructions count; jumps that Ghidra treats as tail calls
    (*CALL_TERMINATOR flow types, e.g. PLT `jmp [GOT]`) are only counted."""
    listing = program.getListing()
    fm = program.getFunctionManager()
    ref_mgr = program.getReferenceManager()
    edges = []
    unresolved = 0
    tail_jumps = 0
    for caller in funcs:
        if caller.isExternal():
            continue
        for instr in listing.getInstructions(caller.getBody(), True):
            flow = instr.getFlowType()
            if not flow.isCall():
                continue
            if flow.isTerminal():
                tail_jumps += 1
                continue
            targets = []
            for ref in ref_mgr.getReferencesFrom(instr.getAddress()):
                if not ref.getReferenceType().isCall():
                    continue
                callee = canonical_function(program, fm.getFunctionAt(ref.getToAddress()))
                if callee is not None:
                    targets.append(callee)
            if not targets:
                unresolved += 1
            seen = set()
            for callee in targets:
                if func_key(callee) in seen:
                    continue
                seen.add(func_key(callee))
                edges.append((caller, callee, instr.getAddress()))
    return edges, unresolved, tail_jumps


def operand_encodes_address(instr, op_index, target):
    """True if operand op_index of instr directly names target.

    Covers absolute addresses/immediates and RIP-relative memory operands."""
    if op_index < 0 or op_index >= instr.getNumOperands():
        return False
    from ghidra.program.model.address import Address
    from ghidra.program.model.scalar import Scalar
    from ghidra.program.model.lang import Register

    objs = list(instr.getOpObjects(op_index))
    offset = target.getOffset()
    for obj in objs:
        if isinstance(obj, Address) and obj == target:
            return True
    regs = [o for o in objs if isinstance(o, Register)]
    scalars = [o for o in objs if isinstance(o, Scalar)]
    pc = program_counter_name(instr)
    if regs and all(r.getName() == pc for r in regs) and len(scalars) == 1:
        # [RIP + disp]: displacement is relative to the next instruction.
        next_addr = instr.getAddress().add(instr.getLength())
        return next_addr.add(scalars[0].getSignedValue()) == target
    if not regs:
        return any(s.getUnsignedValue() == offset for s in scalars)
    return False


_pc_cache = {}


def program_counter_name(instr):
    lang = instr.getProgram().getLanguage()
    key = str(lang.getLanguageID())
    if key not in _pc_cache:
        _pc_cache[key] = lang.getProgramCounter().getName()
    return _pc_cache[key]


SHORT_STRING_MIN_LENGTH = 2
SHORT_STRING_MAX_LENGTH = 4096
_STRING_BYTES = set(range(0x20, 0x7f)) | {0x09, 0x0a, 0x0d}


def eligible_string_block(block):
    return (block is not None and block.isLoaded() and block.isInitialized()
            and not block.isExecute() and block.getName() != EXTERNAL_BLOCK)


def short_string_length(memory, block, addr, min_length):
    """Length (excluding the NUL) of a printable ASCII C string at addr, or None."""
    length = 0
    cur = addr
    while length <= SHORT_STRING_MAX_LENGTH:
        if not block.contains(cur):
            return None
        byte = memory.getByte(cur) & 0xff
        if byte == 0:
            return length if length >= min_length else None
        if byte not in _STRING_BYTES:
            return None
        length += 1
        cur = cur.add(1)
    return None


def define_referenced_strings(program, min_length=SHORT_STRING_MIN_LENGTH):
    """Define strings that auto-analysis skipped for being shorter than its
    minimum string length, but only where an instruction takes their address.

    A target qualifies when all of these hold:
      * an instruction operand encodes the address itself (LEA/MOV of the
        address, absolute or RIP-relative) and the reference is an address
        use (DATA), not a load/store of the bytes there;
      * it lies in a loaded, initialized, non-executable block;
      * it holds at least min_length printable ASCII characters (plus tab,
        CR, LF) followed by a NUL inside the same block;
      * every byte of the string and its NUL is still undefined, so nothing
        Ghidra already typed is overwritten.
    Returns the addresses of the strings created."""
    from ghidra.program.model.data import DataUtilities, TerminatedStringDataType
    from ghidra.program.model.util import CodeUnitInsertionException

    listing = program.getListing()
    memory = program.getMemory()
    candidates = {}
    for instr in listing.getInstructions(True):
        for ref in instr.getReferencesFrom():
            ref_type = ref.getReferenceType()
            if not ref_type.isData() or ref_type.isRead() or ref_type.isWrite():
                continue
            target = ref.getToAddress()
            if not target.isMemoryAddress() or target in candidates:
                continue
            if not operand_encodes_address(instr, ref.getOperandIndex(), target):
                continue
            block = memory.getBlock(target)
            if not eligible_string_block(block):
                continue
            length = short_string_length(memory, block, target, min_length)
            if length is None:
                continue
            end = target.add(length)  # the terminating NUL
            if not DataUtilities.isUndefinedRange(program, target, end):
                continue
            candidates[target] = length + 1

    created = []
    tx = program.startTransaction("Define instruction-referenced short strings")
    try:
        for target in sorted(candidates):
            try:
                listing.createData(target, TerminatedStringDataType.dataType, candidates[target])
            except CodeUnitInsertionException:
                continue
            created.append(target)
    finally:
        program.endTransaction(tx, True)
    return created


def collect_strings(program):
    from ghidra.program.util import DefinedStringIterator

    listing = program.getListing()
    fm = program.getFunctionManager()
    ref_mgr = program.getReferenceManager()
    memory = program.getMemory()
    rows = []
    for data in DefinedStringIterator.forProgram(program):
        addr = data.getAddress()
        block = memory.getBlock(addr)
        if (block is None or not block.isLoaded() or not block.isInitialized()
                or block.getName() == EXTERNAL_BLOCK):
            continue
        value = data.getValue()
        text = str(value) if value is not None else ""
        refs = []
        for ref in ref_mgr.getReferencesTo(addr):
            instr = listing.getInstructionAt(ref.getFromAddress())
            if instr is None or not operand_encodes_address(instr, ref.getOperandIndex(), addr):
                continue
            func = fm.getFunctionContaining(instr.getAddress())
            refs.append((func, instr.getAddress()))
        refs.sort(key=lambda r: r[1])
        rows.append({
            "address": str(addr),
            "string": text,
            "block": block.getName(),
            "refs": refs,
        })
    return rows


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def export(program, out_dir, strings_defined=0):
    funcs = collect_functions(program)
    edges, unresolved_calls, tail_jumps = collect_calls(program, funcs)

    callees = {func_key(f): {} for f in funcs}
    callers = {func_key(f): {} for f in funcs}
    for caller, callee, _ in edges:
        callees.setdefault(func_key(caller), {})[func_key(callee)] = callee
        callers.setdefault(func_key(callee), {})[func_key(caller)] = caller

    def ref_list(mapping):
        return [{"address": k, "name": f.getName()} for k, f in sorted(mapping.items())]

    func_records = []
    for f in funcs:
        key = func_key(f)
        thunk_target = f.getThunkedFunction(True) if f.isThunk() else None
        func_records.append({
            "entry": key,
            "name": f.getName(),
            "size": 0 if f.isExternal() else int(f.getBody().getNumAddresses()),
            "kind": function_kind(program, f),
            "library": f.getExternalLocation().getLibraryName() if f.isExternal() else None,
            "thunk_target": thunk_target.getName() if thunk_target is not None else None,
            "calls": ref_list(callees.get(key, {})),
            "called_by": ref_list(callers.get(key, {})),
        })

    with open(out_dir / "functions.json", "w", encoding="utf-8") as fh:
        json.dump(func_records, fh, indent=2, ensure_ascii=False)

    def joined(items):
        return ";".join(f"{i['name']}@{i['address']}" for i in items)

    write_csv(out_dir / "functions.csv",
              ["entry", "name", "size", "kind", "library", "thunk_target", "calls", "called_by"],
              [[r["entry"], r["name"], r["size"], r["kind"], r["library"] or "",
                r["thunk_target"] or "", joined(r["calls"]), joined(r["called_by"])]
               for r in func_records])

    write_csv(out_dir / "calls.csv",
              ["caller_entry", "caller", "callee_entry", "callee", "call_address"],
              [[func_key(a), a.getName(), func_key(b), b.getName(), str(site)]
               for a, b, site in sorted(edges, key=lambda e: e[2])])

    strings = collect_strings(program)
    string_rows = []
    unreferenced = 0
    referenced_outside_function = 0
    for s in strings:
        in_func = [(f, a) for f, a in s["refs"] if f is not None]
        if not in_func:
            unreferenced += 1
            if s["refs"]:
                referenced_outside_function += 1
        if not s["refs"]:
            string_rows.append([s["address"], s["string"], s["block"], "", "", ""])
        for f, a in s["refs"]:
            string_rows.append([s["address"], s["string"], s["block"],
                                f.getName() if f else "", func_key(f) if f else "", str(a)])
    write_csv(out_dir / "strings.csv",
              ["address", "string", "block", "function", "function_entry", "ref_address"],
              string_rows)

    kinds = {}
    for r in func_records:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    summary = {
        "program": program.getName(),
        "functions_by_kind": kinds,
        "functions_total": len(func_records),
        "strings": len(strings),
        "strings_defined_from_references": strings_defined,
        "strings_unreferenced_by_functions": unreferenced,
        "strings_referenced_only_outside_functions": referenced_outside_function,
        "string_references": sum(len(s["refs"]) for s in strings),
        "call_relations": len(edges),
        "call_relations_distinct_pairs": len({(func_key(a), func_key(b)) for a, b, _ in edges}),
        "call_instructions_unresolved": unresolved_calls,
        "tail_call_jumps_excluded": tail_jumps,
    }
    with open(out_dir / "summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)
    return summary


def main():
    args = parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        sys.exit(f"binary not found: {binary}")
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    project_dir = out_dir / PROJECT_DIR_NAME
    project_dir.mkdir(exist_ok=True)

    pyghidra = start_ghidra()
    project = pyghidra.open_project(str(project_dir), PROJECT_NAME, create=True)
    try:
        program_path = import_and_analyze(pyghidra, project, binary)
        with pyghidra.program_context(project, program_path) as program:
            pyghidra.analyze(program)
            created = define_referenced_strings(program, args.min_short_string)
            program.save("Auto analysis", pyghidra.task_monitor())
            summary = export(program, out_dir, strings_defined=len(created))
    finally:
        project.close()
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
