// Pre-analysis script: overrides analysis options before auto-analysis runs.
// Usage (headless): -preScript SetAnalysisOptions.java ["Option Name=value" ...]
// An unknown option name or a value that does not read back as requested aborts
// processing of the program, so no JSON is written for it and run_batch.sh fails.
//@category Analysis

import java.util.LinkedHashMap;
import java.util.Map;

import ghidra.app.util.headless.HeadlessScript;
import ghidra.framework.options.Options;
import ghidra.program.model.listing.Program;

public class SetAnalysisOptions extends HeadlessScript {

	@Override
	protected void run() throws Exception {
		Map<String, String> requested = new LinkedHashMap<>();
		for (String arg : getScriptArgs()) {
			int eq = arg.indexOf('=');
			if (eq <= 0) {
				fail("malformed option (expected 'Name=value'): " + arg);
			}
			requested.put(arg.substring(0, eq).trim(), arg.substring(eq + 1).trim());
		}
		if (requested.isEmpty()) {
			println("no analysis option overrides");
			return;
		}

		Options options = currentProgram.getOptions(Program.ANALYSIS_PROPERTIES);
		for (Map.Entry<String, String> e : requested.entrySet()) {
			if (!options.contains(e.getKey())) {
				fail("unknown analysis option for " + currentProgram.getName() + ": " +
					e.getKey());
			}
		}
		setAnalysisOptions(currentProgram, requested);

		for (Map.Entry<String, String> e : requested.entrySet()) {
			String actual = options.getValueAsString(e.getKey());
			if (actual == null || !actual.equalsIgnoreCase(e.getValue())) {
				fail("option '" + e.getKey() + "' reads back as '" + actual +
					"', requested '" + e.getValue() + "'");
			}
			println("analysis option set: " + e.getKey() + "=" + actual);
		}
	}

	private void fail(String message) throws Exception {
		printerr(message);
		setHeadlessContinuationOption(HeadlessContinuationOption.ABORT);
		throw new IllegalArgumentException(message);
	}
}
