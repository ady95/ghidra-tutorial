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
import java.util.LinkedHashSet;
import java.util.List;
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
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;
import ghidra.program.util.DefinedStringIterator;

public class FuncReport extends GhidraScript {

	/** One referencing site of a string: the instruction address and its function (may be null). */
	private record RefSite(Address from, Function function, String refType, boolean viaPointer) {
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
		List<Function> functions = new ArrayList<>();
		FunctionIterator it = fm.getFunctions(true);
		while (it.hasNext()) {
			functions.add(it.next());
		}
		FunctionIterator ext = fm.getExternalFunctions();
		while (ext.hasNext()) {
			functions.add(ext.next());
		}

		StringBuilder funcSection = new StringBuilder();
		funcSection.append("## 1. Functions\n\n");
		funcSection.append(
			"| Entry | Name | Size (bytes) | External | Thunk | Callers | Callees |\n");
		funcSection.append("|---|---|---:|:---:|:---:|---:|---|\n");
		for (Function f : functions) {
			monitor.checkCancelled();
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
					.append(f.isExternal() ? "-" : Long.toString(size))
					.append(" | ")
					.append(f.isExternal() ? "Y" : "")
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

		int stringCount = 0;
		int unreferenced = 0;
		int loadedCount = 0;
		int loadedUnreferenced = 0;
		for (Data data : DefinedStringIterator.forProgram(currentProgram)) {
			monitor.checkCancelled();
			stringCount++;

			List<RefSite> sites = collectRefs(data, rm, listing);
			Set<String> funcNames = new TreeSet<>();
			for (RefSite s : sites) {
				if (s.function() != null) {
					funcNames.add(s.function().getName(true));
				}
			}
			MemoryBlock block = currentProgram.getMemory().getBlock(data.getAddress());
			boolean loaded = block != null && block.isLoaded();
			if (loaded) {
				loadedCount++;
			}
			if (funcNames.isEmpty()) {
				unreferenced++;
				if (loaded) {
					loadedUnreferenced++;
				}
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
					.append(md(block == null ? "?" : block.getName() + (loaded ? "" : " (not loaded)")))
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
			pw.println("| Functions (internal + external) | " + functions.size() + " |");
			pw.println("| Defined strings | " + stringCount + " |");
			pw.println("| Strings not referenced by any function | " + unreferenced + " |");
			pw.println("| Defined strings in loaded memory | " + loadedCount + " |");
			pw.println("| ... of which not referenced by any function | " + loadedUnreferenced +
				" |");
		}
		println("Report written to " + outFile.getAbsolutePath() + " (" + functions.size() +
			" functions, " + stringCount + " strings, " + unreferenced + " unreferenced)");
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
						false));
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
								true));
							followed = true;
						}
					}
				}
				if (!followed) {
					sites.add(new RefSite(from, getFunctionContaining(from),
						r.getReferenceType().getName(), false));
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
