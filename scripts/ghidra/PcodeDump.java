// 부록A: Claude Code(Claude Opus 5.5)가 작성하고 직접 실행해 고친 P-code 덤프 스크립트
// Dump raw P-code, High P-code and C pseudocode lines for an address range.
// Usage (headless): -postScript PcodeDump.java <start> <end(exclusive)> <outfile>
// @category PCode

import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

import ghidra.app.decompiler.ClangLine;
import ghidra.app.decompiler.ClangToken;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileOptions;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.component.DecompilerUtils;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.pcode.HighFunction;
import ghidra.program.model.pcode.HighVariable;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.pcode.PcodeOpAST;
import ghidra.program.model.pcode.Varnode;

public class PcodeDump extends GhidraScript {

	private AddressSet range;

	@Override
	protected void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length != 3) {
			printerr("usage: PcodeDump.java <start> <end(exclusive)> <outfile>");
			return;
		}
		Address start = toAddr(args[0]);
		Address end = toAddr(args[1]);
		if (start == null || end == null || end.compareTo(start) <= 0) {
			printerr("invalid range: " + args[0] + " - " + args[1]);
			return;
		}
		range = new AddressSet(start, end.subtract(1));

		try (PrintWriter out = new PrintWriter(args[2], "UTF-8")) {
			out.printf("Program : %s%n", currentProgram.getName());
			out.printf("Range   : [%s, %s)%n%n", start, end);

			dumpRaw(out);

			Function func = getFunctionContaining(start);
			if (func == null) {
				out.println("No function contains " + start);
				return;
			}
			out.printf("Function: %s @ %s%n%n", func.getName(), func.getEntryPoint());

			DecompInterface ifc = new DecompInterface();
			ifc.setOptions(new DecompileOptions());
			ifc.toggleSyntaxTree(true);
			ifc.toggleCCode(true);
			ifc.setSimplificationStyle("decompile");
			if (!ifc.openProgram(currentProgram)) {
				out.println("Decompiler failed to open program: " + ifc.getLastMessage());
				return;
			}
			try {
				DecompileResults res = ifc.decompileFunction(func, 60, monitor);
				if (!res.decompileCompleted()) {
					out.println("Decompile failed: " + res.getErrorMessage());
					return;
				}
				dumpHigh(out, res.getHighFunction());
				dumpC(out, res);
			}
			finally {
				ifc.dispose();
			}
		}
		println("PcodeDump: wrote " + args[2]);
	}

	// ---- Output 1: instructions and raw P-code ----
	private void dumpRaw(PrintWriter out) {
		out.println("=== [1] Instructions and raw P-code ===");
		InstructionIterator it = currentProgram.getListing().getInstructions(range, true);
		while (it.hasNext()) {
			Instruction insn = it.next();
			out.printf("%s  %-40s (len %d)%n", insn.getAddress(), insn, insn.getLength());
			PcodeOp[] ops = insn.getPcode();
			if (ops.length == 0) {
				out.println("      (no p-code)");
			}
			for (PcodeOp op : ops) {
				out.println("      " + formatOp(op, false));
			}
		}
		out.println();
	}

	// ---- Output 2: High P-code ops originating from the range ----
	private void dumpHigh(PrintWriter out, HighFunction hf) {
		out.println("=== [2] High P-code ops from range (after decompilation) ===");
		List<PcodeOpAST> ops = new ArrayList<>();
		Iterator<PcodeOpAST> it = hf.getPcodeOps();
		while (it.hasNext()) {
			PcodeOpAST op = it.next();
			if (range.contains(op.getSeqnum().getTarget())) {
				ops.add(op);
			}
		}
		ops.sort((a, b) -> a.getSeqnum().compareTo(b.getSeqnum()));
		if (ops.isEmpty()) {
			out.println("  (no surviving ops)");
		}
		for (PcodeOpAST op : ops) {
			out.printf("%s:%-3d %s%n", op.getSeqnum().getTarget(), op.getSeqnum().getTime(),
				formatOp(op, true));
		}
		out.println();
	}

	// ---- Output 3: C lines whose tokens map into the range ----
	private void dumpC(PrintWriter out, DecompileResults res) {
		out.println("=== [3] C pseudocode lines mapped to range ===");
		List<ClangLine> lines = DecompilerUtils.toLines(res.getCCodeMarkup());
		boolean any = false;
		for (ClangLine line : lines) {
			if (lineInRange(line)) {
				StringBuilder text = new StringBuilder();
				for (ClangToken tok : line.getAllTokens()) {
					text.append(tok.getText());
				}
				out.printf("%4d: %s%n", line.getLineNumber(), text.toString().strip());
				any = true;
			}
		}
		if (!any) {
			out.println("  (no C line maps to this range)");
		}
		out.println();
	}

	private boolean lineInRange(ClangLine line) {
		for (ClangToken tok : line.getAllTokens()) {
			Address min = tok.getMinAddress();
			Address max = tok.getMaxAddress();
			if (min != null && max != null && range.intersects(min, max)) {
				return true;
			}
		}
		return false;
	}

	// ---- formatting helpers ----
	private String formatOp(PcodeOp op, boolean high) {
		StringBuilder sb = new StringBuilder();
		Varnode outVn = op.getOutput();
		if (outVn != null) {
			sb.append(formatVarnode(outVn, high)).append(" = ");
		}
		sb.append(op.getMnemonic());
		for (int i = 0; i < op.getNumInputs(); i++) {
			sb.append(i == 0 ? " " : ", ").append(formatVarnode(op.getInput(i), high));
		}
		return sb.toString();
	}

	private String formatVarnode(Varnode vn, boolean high) {
		String base;
		if (vn.isRegister()) {
			Register reg = currentProgram.getLanguage().getRegister(vn.getAddress(), vn.getSize());
			base = (reg != null ? reg.getName() : vn.getAddress().toString()) + ":" + vn.getSize();
		}
		else if (vn.isConstant()) {
			base = String.format("const:0x%x:%d", vn.getOffset(), vn.getSize());
		}
		else if (vn.isUnique()) {
			base = String.format("unique:0x%x:%d", vn.getOffset(), vn.getSize());
		}
		else {
			base = String.format("(%s:0x%x:%d)", vn.getAddress().getAddressSpace().getName(),
				vn.getOffset(), vn.getSize());
		}
		if (high) {
			HighVariable hv = vn.getHigh();
			if (hv != null && hv.getName() != null && !"UNNAMED".equals(hv.getName()) && !vn.isConstant()) {
				base += "{" + hv.getName() + "}";
			}
		}
		return base;
	}
}
