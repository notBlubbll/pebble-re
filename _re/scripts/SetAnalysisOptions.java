// Analysis tuning for the headless 2001 import (preScript).
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;
import ghidra.program.model.listing.Program;

public class SetAnalysisOptions extends GhidraScript {
    public void run() throws Exception {
        // Analysis options live in the program's ANALYSIS_PROPERTIES option set.
        Options opts = currentProgram.getOptions(Program.ANALYSIS_PROPERTIES);
        for (String n : opts.getOptionNames()) {
            println("OPT " + n + " = " + opts.getValueAsString(n));
        }
        setBool(opts, "Decompiler Parameter ID", false);
        setBool(opts, "Aggressive Instruction Finder", true);
    }

    void setBool(Options o, String name, boolean v) {
        if (o.contains(name)) {
            o.setBoolean(name, v);
            println("SET " + name + " = " + v);
        } else {
            println("MISSING option " + name);
        }
    }
}
