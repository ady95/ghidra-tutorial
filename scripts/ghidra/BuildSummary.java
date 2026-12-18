// 프로그램 하나의 요약을 한 줄로 출력하고, 인수로 CSV 경로를 주면 그 파일에 한 줄 덧붙입니다.
// Headless 전용(HeadlessScript): -postScript BuildSummary.java [CSV 경로]
//@category Tutorial

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;

import ghidra.app.util.headless.HeadlessScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;

public class BuildSummary extends HeadlessScript {

	@Override
	protected void run() throws Exception {
		int total = 0;
		int unnamed = 0;
		FunctionIterator it = currentProgram.getFunctionManager().getFunctions(true);
		while (it.hasNext()) {
			Function f = it.next();
			total++;
			if (f.getName().startsWith("FUN_")) {
				unnamed++;
			}
		}
		int external = countExternal();

		String path = currentProgram.getDomainFile().getPathname();
		String lang = currentProgram.getLanguageID().getIdAsString();
		String cspec = currentProgram.getCompilerSpec().getCompilerSpecID().getIdAsString();
		String sha = currentProgram.getExecutableSHA256();
		boolean timedOut = analysisTimeoutOccurred();

		println(String.format("%s | %s | %s | functions=%d FUN_=%d external=%d | timeout=%s",
			path, lang, cspec, total, unnamed, external, timedOut));

		String[] args = getScriptArgs();
		if (args.length > 0) {
			File out = new File(args[0]);
			boolean header = !out.exists();
			try (PrintWriter w = new PrintWriter(new FileWriter(out, true))) {
				if (header) {
					w.println("path,language,compiler,functions,unnamed,external,timeout,sha256");
				}
				w.printf("%s,%s,%s,%d,%d,%d,%s,%s%n", path, lang, cspec, total, unnamed,
					external, timedOut, sha);
			}
		}
	}

	private int countExternal() {
		int n = 0;
		FunctionIterator it = currentProgram.getFunctionManager().getExternalFunctions();
		while (it.hasNext()) {
			it.next();
			n++;
		}
		return n;
	}
}
