// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class Dump2 extends GhidraScript {
    static final String[] NEEDLES = {
        "invalid protocol message", "cannot encode protocol message",
        "src/multiplayer/wire.rs", "PEBBLE_SERVER"
    };

    public void run() throws Exception {
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        for (String needle : NEEDLES) {
            println("================ NEEDLE: " + needle);
            Address hit = currentProgram.getMemory().findBytes(
                currentProgram.getMinAddress(), needle.getBytes("US-ASCII"), null, true, monitor);
            if (hit == null) { println("  not found"); continue; }
            println("  string @ " + hit);
            Set<Function> fns = new LinkedHashSet<>();
            ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(hit);
            while (it.hasNext()) {
                Reference r = it.next();
                Function f = getFunctionContaining(r.getFromAddress());
                println("    ref " + r.getReferenceType() + " from " + r.getFromAddress()
                        + (f != null ? " in " + f.getName() : ""));
                if (f != null) fns.add(f);
            }
            int n = 0;
            for (Function f : fns) {
                if (n++ >= 4) break;
                println("---- FUNCTION " + f.getName() + " @ " + f.getEntryPoint() + " ----");
                DecompileResults res = dec.decompileFunction(f, 90, monitor);
                if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
                    println(res.getDecompiledFunction().getC());
                else println("  fail " + (res == null ? "null" : res.getErrorMessage()));
            }
        }
        dec.dispose();
    }
}
