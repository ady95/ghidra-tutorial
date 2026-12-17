// Writes a Markdown report of the current program: functions, defined strings
// and the functions/instructions that reference each string.
//
// GUI (Script Manager): asks for the output file with askFile.
// Headless: pass the output path as the first script argument, e.g.
//   analyzeHeadless <projDir> <projName> -import shop \
//       -scriptPath <dir> -postScript FuncReport.java /tmp/report.md
//
//@category Analysis
//@runtime Java

import java.io.File;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.StringDataInstance;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.FunctionManager;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;
import ghidra.program.util.DefinedStringIterator;

public class FuncReport extends GhidraScript {

	/**
	 * One referencing site of a string: the instruction address and its function (may be null).
	 * {@code direct} is true when the site itself holds the referenced address: an instruction
	 * operand encoding it, or a data unit (e.g. a pointer) at the reference source.
	 */
	private record RefSite(Address from, Function function, String refType, boolean viaPointer,
			boolean direct) {
	}

	@Override
	protected void run() throws Exception {
		if (currentProgram == null) {
			printerr("No program is open.");
			return;
		}

		File outFile = chooseOutputFile();
		if (outFile == null) {
			return;
		}

		FunctionManager fm = currentProgram.getFunctionManager();
		Listing listing = currentProgram.getListing();
		ReferenceManager rm = currentProgram.getReferenceManager();

		// ---- functions -------------------------------------------------------
		// Entries in the EXTERNAL memory block are placeholders the loader creates for
		// imported symbols; they duplicate the external functions and are left out.
		List<Function> functions = new ArrayList<>();
		int externalBlockSkipped = 0;
		FunctionIterator it = fm.getFunctions(true);
		while (it.hasNext()) {
			Function f = it.next();
			MemoryBlock block = currentProgram.getMemory().getBlock(f.getEntryPoint());
			if (block != null && block.isExternalBlock()) {
				externalBlockSkipped++;
				continue;
			}
			functions.add(f);
		}
		FunctionIterator ext = fm.getExternalFunctions();
		while (ext.hasNext()) {
			functions.add(ext.next());
		}

		Map<FuncKind, Integer> kindCounts = new EnumMap<>(FuncKind.class);
		for (FuncKind k : FuncKind.values()) {
			kindCounts.put(k, 0);
		}

		StringBuilder funcSection = new StringBuilder();
		funcSection.append("## 1. Functions\n\n");
		funcSection.append(
			"| Entry | Name | 종류 | Size (bytes) | Thunk | Callers | Callees |\n");
		funcSection.append("|---|---|---|---:|:---:|---:|---|\n");
		for (Function f : functions) {
			monitor.checkCancelled();
			FuncKind kind = kindOf(f);
			kindCounts.merge(kind, 1, Integer::sum);
			String name = f.getName(true);
			if (f.isThunk()) {
				Function target = f.getThunkedFunction(true);
				if (target != null && !target.getName(true).equals(name)) {
					name += " → " + target.getName(true);
				}
			}
			long size = f.isExternal() ? 0 : f.getBody().getNumAddresses();
			int callers = f.getCallingFunctions(monitor).size();
			Set<String> callees = new TreeSet<>();
			for (Function c : f.getCalledFunctions(monitor)) {
				callees.add(c.getName(true));
			}
			funcSection.append("| ")
					.append(f.getEntryPoint())
					.append(" | ")
					.append(md(name))
					.append(" | ")
					.append(kind.label)
					.append(" | ")
					.append(f.isExternal() ? "-" : Long.toString(size))
					.append(" | ")
					.append(f.isThunk() ? "Y" : "")
					.append(" | ")
					.append(callers)
					.append(" | ")
					.append(callees.isEmpty() ? "" : md(String.join(", ", callees)))
					.append(" |\n");
		}

		// ---- strings ---------------------------------------------------------
		StringBuilder strSection = new StringBuilder();
		strSection.append("## 2. Strings\n\n");
		strSection.append(
			"| Address | Block | Content | Referencing functions | Reference sites (type) |\n");
		strSection.append("|---|---|---|---|---|\n");

		// Only strings in blocks that are loaded at run time are listed; file-only data
		// such as section name tables and .comment is counted and skipped.
		int definedCount = 0;
		int notLoadedSkipped = 0;
		int stringCount = 0;
		int unreferenced = 0;
		int rawRefCount = 0;
		int directRefCount = 0;
		for (Data data : DefinedStringIterator.forProgram(currentProgram)) {
			monitor.checkCancelled();
			definedCount++;
			MemoryBlock block = currentProgram.getMemory().getBlock(data.getAddress());
			if (block == null || !block.isLoaded()) {
				notLoadedSkipped++;
				continue;
			}
			stringCount++;

			List<RefSite> allSites = collectRefs(data, rm, listing);
			List<RefSite> sites = new ArrayList<>();
			for (RefSite s : allSites) {
				if (s.direct()) {
					sites.add(s);
				}
			}
			rawRefCount += allSites.size();
			directRefCount += sites.size();

			Set<String> funcNames = new TreeSet<>();
			for (RefSite s : sites) {
				if (s.function() != null) {
					funcNames.add(s.function().getName(true));
				}
			}
			if (funcNames.isEmpty()) {
				unreferenced++;
			}

			List<String> siteText = new ArrayList<>();
			for (RefSite s : sites) {
				String fn = s.function() != null ? s.function().getName(true) : "no function";
				siteText.add(md(s.from() + " (" + fn + ", " + s.refType() +
					(s.viaPointer() ? " via pointer" : "") + ")"));
			}

			String value = StringDataInstance.getStringDataInstance(data).getStringValue();
			strSection.append("| ")
					.append(data.getAddress())
					.append(" | ")
					.append(md(block.getName()))
					.append(" | ")
					.append(md(value == null ? "" : visible(value)))
					.append(" | ")
					.append(md(String.join(", ", funcNames)))
					.append(" | ")
					.append(String.join("<br>", siteText))
					.append(" |\n");
		}

		// ---- write -----------------------------------------------------------
		try (PrintWriter pw = new PrintWriter(outFile, StandardCharsets.UTF_8)) {
			pw.println("# Function report: " + md(currentProgram.getName()));
			pw.println();
			pw.println("- Image base: " + currentProgram.getImageBase());
			pw.println("- Language: " + currentProgram.getLanguageID());
			pw.println();
			pw.print(funcSection);
			pw.println();
			pw.print(strSection);
			pw.println();
			pw.println("## 3. Summary");
			pw.println();
			pw.println("| Item | Count |");
			pw.println("|---|---:|");
			pw.println("| Functions listed | " + functions.size() + " |");
			for (FuncKind k : FuncKind.values()) {
				pw.println("| ... " + k.label + " | " + kindCounts.get(k) + " |");
			}
			pw.println("| EXTERNAL block entries omitted (duplicates of external functions) | " +
				externalBlockSkipped + " |");
			pw.println("| Defined strings (all blocks) | " + definedCount + " |");
			pw.println("| Strings omitted (block not loaded at run time) | " + notLoadedSkipped +
				" |");
			pw.println("| Strings listed (loaded blocks) | " + stringCount + " |");
			pw.println("| ... of which not referenced by any function | " + unreferenced + " |");
			pw.println("| Reference sites to listed strings, before filtering | " + rawRefCount +
				" |");
			pw.println("| Reference sites kept (operand holds the string address) | " +
				directRefCount + " |");
			pw.println("| Reference sites filtered out | " + (rawRefCount - directRefCount) + " |");
		}
		println("Report written to " + outFile.getAbsolutePath() + " (" + functions.size() +
			" functions, " + stringCount + " strings listed, " + notLoadedSkipped +
			" not-loaded strings omitted, " + directRefCount + "/" + rawRefCount +
			" reference sites kept)");
	}

	/** Function kinds shown in the 종류 column. */
	private enum FuncKind {
		INTERNAL("내부 함수"), PLT_THUNK("PLT 썽크"), EXTERNAL("외부 함수");

		final String label;

		FuncKind(String label) {
			this.label = label;
		}
	}

	/**
	 * External functions live in the EXTERNAL address space; a thunk in program memory whose
	 * final target is external is an import stub (.plt/.plt.sec/.plt.got). Everything else,
	 * including thunks to other program functions, is internal.
	 */
	private static FuncKind kindOf(Function f) {
		if (f.isExternal()) {
			return FuncKind.EXTERNAL;
		}
		if (f.isThunk()) {
			Function target = f.getThunkedFunction(true);
			if (target != null && target.isExternal()) {
				return FuncKind.PLT_THUNK;
			}
		}
		return FuncKind.INTERNAL;
	}

	private File chooseOutputFile() throws Exception {
		if (isRunningHeadless()) {
			String[] args = getScriptArgs();
			if (args.length < 1 || args[0].isBlank()) {
				printerr("Usage (headless): -postScript FuncReport.java <output.md>");
				return null;
			}
			return new File(args[0]);
		}
		return askFile("Save function report (Markdown)", "Save");
	}

	/**
	 * Collects references to any byte of the string. A reference from a data pointer
	 * (e.g. a string table) is followed one level to the code that reads that pointer.
	 * Analysis also adds references from instructions that merely pass the value on
	 * (e.g. a PARAM reference on MOV RDI,RAX after LEA RAX,[str]); such sites are
	 * returned with {@code direct == false}.
	 */
	private List<RefSite> collectRefs(Data data, ReferenceManager rm, Listing listing)
			throws Exception {
		Set<RefSite> sites = new LinkedHashSet<>();
		Address a = data.getMinAddress();
		Address end = data.getMaxAddress();
		while (a != null && a.compareTo(end) <= 0) {
			ReferenceIterator refs = rm.getReferencesTo(a);
			while (refs.hasNext()) {
				Reference r = refs.next();
				Address from = r.getFromAddress();
				if (!from.isMemoryAddress()) {
					continue;
				}
				Instruction insn = listing.getInstructionContaining(from);
				if (insn != null) {
					sites.add(new RefSite(insn.getAddress(),
						getFunctionContaining(insn.getAddress()), r.getReferenceType().getName(),
						false, operandHoldsAddress(insn, r.getToAddress())));
					continue;
				}
				Data ptr = listing.getDataContaining(from);
				boolean followed = false;
				if (ptr != null && ptr.isPointer()) {
					ReferenceIterator ptrRefs = rm.getReferencesTo(ptr.getAddress());
					while (ptrRefs.hasNext()) {
						Reference pr = ptrRefs.next();
						Instruction pi = listing.getInstructionContaining(pr.getFromAddress());
						if (pi != null) {
							sites.add(new RefSite(pi.getAddress(),
								getFunctionContaining(pi.getAddress()), pr.getReferenceType().getName(),
								true, operandHoldsAddress(pi, pr.getToAddress())));
							followed = true;
						}
					}
				}
				if (!followed) {
					sites.add(new RefSite(from, getFunctionContaining(from),
						r.getReferenceType().getName(), false, true));
				}
			}
			if (a.equals(end)) {
				break;
			}
			a = a.next();
		}
		List<RefSite> sorted = new ArrayList<>(sites);
		sorted.sort(Comparator.comparing(RefSite::from));
		return sorted;
	}

	/**
	 * True if some operand of the instruction encodes the target address itself, as an
	 * address or as a scalar (Ghidra resolves PC-relative operands such as
	 * LEA RAX,[RIP+0xd97] to the absolute scalar 0x102004). Register-only operands that
	 * carry a previously loaded address do not count.
	 */
	private static boolean operandHoldsAddress(Instruction insn, Address target) {
		for (int i = 0; i < insn.getNumOperands(); i++) {
			for (Object o : insn.getOpObjects(i)) {
				if (o instanceof Address a && a.equals(target)) {
					return true;
				}
				if (o instanceof Scalar sc && sc.getUnsignedValue() == target.getOffset()) {
					return true;
				}
			}
		}
		return false;
	}

	/** Shows control characters as escapes so each string stays on one table row. */
	private static String visible(String s) {
		StringBuilder sb = new StringBuilder();
		for (int i = 0; i < s.length(); i++) {
			char c = s.charAt(i);
			switch (c) {
				case '\n' -> sb.append("\\n");
				case '\r' -> sb.append("\\r");
				case '\t' -> sb.append("\\t");
				case '\\' -> sb.append("\\\\");
				default -> {
					if (c < 0x20 || c == 0x7f) {
						sb.append(String.format("\\x%02x", (int) c));
					}
					else {
						sb.append(c);
					}
				}
			}
		}
		return sb.toString();
	}

	/** Escapes text for a Markdown table cell. */
	private static String md(String s) {
		StringBuilder sb = new StringBuilder();
		for (int i = 0; i < s.length(); i++) {
			char c = s.charAt(i);
			switch (c) {
				case '\\', '|', '`', '*', '_', '[', ']', '#' -> sb.append('\\').append(c);
				case '<' -> sb.append("&lt;");
				case '>' -> sb.append("&gt;");
				case '&' -> sb.append("&amp;");
				case '\n' -> sb.append(' ');
				default -> sb.append(c);
			}
		}
		return sb.toString();
	}
}
