// 분석 전에 분석 옵션을 바꿉니다. 인수는 "옵션 이름=값" 형식이며 여러 개를 줄 수 있습니다.
// Headless: -preScript SetAnalysisOptions.java "Shared Return Calls=false"
//@category Tutorial

import java.util.Map;

import ghidra.app.script.GhidraScript;

public class SetAnalysisOptions extends GhidraScript {

	@Override
	protected void run() throws Exception {
		Map<String, String> current = getCurrentAnalysisOptionsAndValues(currentProgram);
		for (String arg : getScriptArgs()) {
			int eq = arg.indexOf('=');
			if (eq < 0) {
				throw new IllegalArgumentException("이름=값 형식이 아닙니다: " + arg);
			}
			String name = arg.substring(0, eq);
			String value = arg.substring(eq + 1);
			if (!current.containsKey(name)) {
				throw new IllegalArgumentException("없는 분석 옵션입니다: " + name);
			}
			setAnalysisOption(currentProgram, name, value);
			println(name + ": " + current.get(name) + " -> " + value);
		}
	}
}
