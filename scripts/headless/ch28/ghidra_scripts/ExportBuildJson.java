// Post-analysis script: writes one deterministic JSON summary per program.
// Usage (headless): -postScript ExportBuildJson.java <output-dir> [<meta-dir>]
// With <meta-dir>, also writes <build>.json there describing the analysis
// conditions (Ghidra/Java runtime and every analysis option as applied).
//@category Analysis

import java.io.File;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.framework.Application;
import ghidra.framework.options.Options;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressIterator;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.FunctionManager;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Parameter;
import ghidra.program.model.listing.Program;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.pcode.HighFunction;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.pcode.PcodeOpAST;
import ghidra.program.model.pcode.Varnode;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.SymbolTable;

public class ExportBuildJson extends GhidraScript {

	@Override
	protected void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length < 1) {
			printerr("usage: ExportBuildJson.java <output-dir>");
			return;
		}
		File outDir = new File(args[0]);
		outDir.mkdirs();

		String build = buildName();
		FunctionManager fm = currentProgram.getFunctionManager();

		Map<String, Object> root = new LinkedHashMap<>();
		root.put("build", build);
		root.put("file_name", currentProgram.getName());
		root.put("sha256", currentProgram.getExecutableSHA256());
		root.put("executable_format", currentProgram.getExecutableFormat());
		root.put("language_id", currentProgram.getLanguageID().getIdAsString());
		root.put("compiler_spec_id",
			currentProgram.getCompilerSpec().getCompilerSpecID().getIdAsString());
		root.put("image_base", currentProgram.getImageBase().toString());

		List<Function> all = new ArrayList<>();
		for (FunctionIterator it = fm.getFunctions(true); it.hasNext();) {
			all.add(it.next());
		}
		for (FunctionIterator it = fm.getExternalFunctions(); it.hasNext();) {
			all.add(it.next());
		}
		all.sort(Comparator.comparing((Function f) -> f.getEntryPoint().toString(true))
				.thenComparing((Function f) -> f.getName()));

		List<Map<String, Object>> funcs = new ArrayList<>();
		int internal = 0, thunks = 0, externals = 0, unnamed = 0;
		for (Function f : all) {
			funcs.add(describe(f));
			if (f.isExternal()) {
				externals++;
			}
			else {
				internal++;
				if (f.isThunk()) {
					thunks++;
				}
				if (f.getName().startsWith("FUN_")) {
					unnamed++;
				}
			}
		}

		Map<String, Object> counts = new LinkedHashMap<>();
		counts.put("total", all.size());
		counts.put("internal", internal);
		counts.put("internal_non_thunk", internal - thunks);
		counts.put("thunks", thunks);
		counts.put("external", externals);
		counts.put("unnamed_fun", unnamed);
		root.put("function_counts", counts);

		root.put("main", describeMain(fm));
		root.put("functions", funcs);

		writeJson(new File(outDir, build + ".json"), root);
		if (args.length >= 2) {
			File metaDir = new File(args[1]);
			metaDir.mkdirs();
			writeJson(new File(metaDir, build + ".json"), describeConditions(build));
		}
	}

	private void writeJson(File outFile, Object value) throws Exception {
		Gson gson = new GsonBuilder().setPrettyPrinting().disableHtmlEscaping()
				.serializeNulls().create();
		try (Writer w = Files.newBufferedWriter(outFile.toPath(), StandardCharsets.UTF_8)) {
			gson.toJson(value, w);
			w.write("\n");
		}
		println("wrote " + outFile);
	}

	/** Runtime identity and the analysis options stored in the program after analysis. */
	private Map<String, Object> describeConditions(String build) {
		Map<String, Object> m = new LinkedHashMap<>();
		m.put("build", build);
		m.put("executable_path", currentProgram.getExecutablePath());
		m.put("sha256", currentProgram.getExecutableSHA256());

		Map<String, Object> ghidra = new LinkedHashMap<>();
		ghidra.put("version", Application.getApplicationVersion());
		ghidra.put("release_name", Application.getApplicationReleaseName());
		ghidra.put("build_date", Application.getBuildDate());
		m.put("ghidra", ghidra);

		Map<String, Object> java = new LinkedHashMap<>();
		for (String p : new String[] { "java.version", "java.runtime.version", "java.vendor",
			"java.vm.name", "java.vm.version", "java.home", "os.name", "os.version",
			"os.arch" }) {
			java.put(p, System.getProperty(p));
		}
		m.put("java", java);

		Options opts = currentProgram.getOptions(Program.ANALYSIS_PROPERTIES);
		List<String> names = new ArrayList<>(opts.getOptionNames());
		names.sort(null);
		Map<String, Object> options = new LinkedHashMap<>();
		for (String name : names) {
			Map<String, Object> o = new LinkedHashMap<>();
			o.put("type", String.valueOf(opts.getType(name)));
			o.put("value", opts.getValueAsString(name));
			o.put("default", opts.getDefaultValueAsString(name));
			o.put("is_default", opts.isDefaultValue(name));
			options.put(name, o);
		}
		m.put("analysis_options", options);
		return m;
	}

	/** The build name is the folder that held the imported executable (e.g. "D-O2"). */
	private String buildName() {
		String exe = currentProgram.getExecutablePath();
		if (exe != null) {
			File parent = new File(exe).getParentFile();
			if (parent != null && !parent.getName().isEmpty()) {
				return parent.getName();
			}
		}
		var folder = currentProgram.getDomainFile().getParent();
		if (folder != null && !folder.getName().isEmpty() && !folder.getName().equals("/")) {
			return folder.getName();
		}
		return currentProgram.getName();
	}

	private Map<String, Object> describe(Function f) {
		Map<String, Object> m = new LinkedHashMap<>();
		m.put("name", f.getName(true));
		m.put("entry", f.getEntryPoint().toString(true));
		m.put("size", f.isExternal() ? 0 : f.getBody().getNumAddresses());
		m.put("thunk", f.isThunk());
		m.put("external", f.isExternal());
		if (f.isThunk()) {
			Function target = f.getThunkedFunction(true);
			m.put("thunk_target", target == null ? null : target.getName(true));
		}
		if (f.isExternal() && f.getExternalLocation() != null) {
			m.put("library", f.getExternalLocation().getLibraryName());
		}
		m.put("signature", f.getPrototypeString(false, true));
		m.put("signature_source", String.valueOf(f.getSignatureSource()));
		m.put("calling_convention", f.getCallingConventionName());
		m.put("return_type", f.getReturnType().getDisplayName());
		m.put("return_storage", f.getReturn().getVariableStorage().toString());
		List<Map<String, Object>> params = new ArrayList<>();
		for (Parameter p : f.getParameters()) {
			Map<String, Object> pm = new LinkedHashMap<>();
			pm.put("name", p.getName());
			pm.put("type", p.getDataType().getDisplayName());
			pm.put("storage", p.getVariableStorage().toString());
			params.add(pm);
		}
		m.put("parameters", params);
		m.put("varargs", f.hasVarArgs());
		m.put("no_return", f.hasNoReturn());
		m.put("custom_storage", f.hasCustomVariableStorage());
		return m;
	}

	// ---------------------------------------------------------------- main

	private Map<String, Object> describeMain(FunctionManager fm) throws Exception {
		Map<String, Object> m = new LinkedHashMap<>();
		Function main = null;
		String how = null;

		for (String name : new String[] { "main", "_main", "wmain" }) {
			for (Function f : getGlobalFunctionsSafe(name)) {
				if (!f.isExternal() && !f.isThunk()) {
					main = f;
					how = "symbol:" + name;
					break;
				}
			}
			if (main != null) {
				break;
			}
		}
		if (main == null) {
			main = findMainFromEntry(fm);
			if (main != null) {
				how = "entry:__libc_start_main-arg0";
			}
		}

		m.put("found", main != null);
		m.put("method", how);
		if (main == null) {
			m.put("name", null);
			m.put("address", null);
			m.put("size", null);
			m.put("callees", List.of());
			return m;
		}
		m.put("name", main.getName(true));
		m.put("address", main.getEntryPoint().toString(true));
		m.put("size", main.getBody().getNumAddresses());

		List<Function> callees = new ArrayList<>(main.getCalledFunctions(monitor));
		callees.sort(Comparator.comparing((Function f) -> f.getEntryPoint().toString(true))
				.thenComparing((Function f) -> f.getName()));
		List<Map<String, Object>> out = new ArrayList<>();
		for (Function c : callees) {
			Map<String, Object> e = new LinkedHashMap<>();
			Function resolved = c.isThunk() ? c.getThunkedFunction(true) : c;
			e.put("name", c.getName(true));
			e.put("resolved_name", resolved == null ? c.getName(true) : resolved.getName(true));
			e.put("address", c.getEntryPoint().toString(true));
			e.put("thunk", c.isThunk());
			e.put("external", resolved != null && resolved.isExternal());
			out.add(e);
		}
		m.put("callees", out);
		return m;
	}

	private List<Function> getGlobalFunctionsSafe(String name) {
		List<Function> r = getGlobalFunctions(name);
		return r == null ? List.of() : r;
	}

	/**
	 * For stripped ELF builds: find the call to __libc_start_main in the entry
	 * function and resolve its first argument (the address of main).
	 */
	private Function findMainFromEntry(FunctionManager fm) throws Exception {
		SymbolTable st = currentProgram.getSymbolTable();
		List<Function> entries = new ArrayList<>();
		for (AddressIterator it = st.getExternalEntryPointIterator(); it.hasNext();) {
			Function f = fm.getFunctionAt(it.next());
			if (f != null && !entries.contains(f)) {
				entries.add(f);
			}
		}
		entries.sort(Comparator.comparing(f -> f.getEntryPoint().toString(true)));

		DecompInterface di = new DecompInterface();
		try {
			di.openProgram(currentProgram);
			for (Function entry : entries) {
				if (!callsLibcStartMain(entry)) {
					continue;
				}
				DecompileResults res = di.decompileFunction(entry, 60, monitor);
				HighFunction hf = res == null ? null : res.getHighFunction();
				if (hf == null) {
					continue;
				}
				for (var it = hf.getPcodeOps(); it.hasNext();) {
					PcodeOpAST op = it.next();
					if (op.getOpcode() != PcodeOp.CALL || op.getNumInputs() < 2) {
						continue;
					}
					Function callee = fm.getFunctionAt(op.getInput(0).getAddress());
					if (!isLibcStartMain(callee)) {
						continue;
					}
					Address a = resolvePointer(op.getInput(1), 0);
					if (a != null) {
						Function f = fm.getFunctionAt(a);
						if (f == null) {
							f = createFunction(a, null);
						}
						if (f != null) {
							return f;
						}
					}
				}
			}
		}
		finally {
			di.dispose();
		}
		return findMainByReferenceScan(fm, entries);
	}

	private boolean callsLibcStartMain(Function f) {
		for (Function c : f.getCalledFunctions(monitor)) {
			if (isLibcStartMain(c)) {
				return true;
			}
		}
		return false;
	}

	private boolean isLibcStartMain(Function f) {
		if (f == null) {
			return false;
		}
		Function t = f.isThunk() ? f.getThunkedFunction(true) : f;
		String n = t == null ? f.getName() : t.getName();
		return n.equals("__libc_start_main") || n.equals("__libc_start_main_impl");
	}

	/** Resolve a pcode value to a code address: constants, copies and loads from constant pointers. */
	private Address resolvePointer(Varnode v, int depth) throws Exception {
		if (v == null || depth > 8) {
			return null;
		}
		if (v.isConstant()) {
			return toCodeAddress(v.getOffset());
		}
		if (v.isAddress()) {
			return readPointer(v.getAddress());
		}
		PcodeOp def = v.getDef();
		if (def == null) {
			return null;
		}
		switch (def.getOpcode()) {
			case PcodeOp.COPY:
			case PcodeOp.CAST:
			case PcodeOp.INT_ZEXT:
				return resolvePointer(def.getInput(0), depth + 1);
			case PcodeOp.PTRSUB:
			case PcodeOp.INT_ADD:
				if (def.getInput(0).isConstant() && def.getInput(1).isConstant()) {
					return toCodeAddress(def.getInput(0).getOffset() + def.getInput(1).getOffset());
				}
				return null;
			case PcodeOp.LOAD: {
				Address p = resolvePointer(def.getInput(1), depth + 1);
				return p == null ? null : readPointer(p);
			}
			default:
				return null;
		}
	}

	private Address toCodeAddress(long offset) {
		Address a = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(offset);
		return currentProgram.getMemory().contains(a) ? a : null;
	}

	private Address readPointer(Address at) throws Exception {
		Memory mem = currentProgram.getMemory();
		if (!mem.contains(at)) {
			return null;
		}
		int ptrSize = currentProgram.getDefaultPointerSize();
		long val = ptrSize == 8 ? mem.getLong(at) : (mem.getInt(at) & 0xffffffffL);
		Address a = toCodeAddress(val);
		if (a != null && mem.getBlock(a) != null && mem.getBlock(a).isExecute()) {
			return a;
		}
		return null;
	}

	/** Fallback: the only code reference from the entry stub that is not a call target. */
	private Function findMainByReferenceScan(FunctionManager fm, List<Function> entries) {
		for (Function entry : entries) {
			if (!callsLibcStartMain(entry)) {
				continue;
			}
			for (Instruction ins : currentProgram.getListing().getInstructions(entry.getBody(),
				true)) {
				for (Reference r : ins.getReferencesFrom()) {
					if (r.getReferenceType().isCall() || r.getReferenceType().isFlow()) {
						continue;
					}
					Function f = fm.getFunctionAt(r.getToAddress());
					if (f != null && !f.isThunk() && !f.isExternal() && f != entry) {
						return f;
					}
				}
			}
		}
		return null;
	}
}
