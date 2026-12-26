// Find the joined / portal handlers: locate tag & field-name strings, list code
// refs and decompile the referencing functions.
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class FindJoined extends GhidraScript {
    static final String[] NEEDLES = {
        "open_both", "exit_open_both", "watch_realms", "portal_lead",
        "portal_opened", "editable"
    };

    public void run() throws Exception {
        DecompInterface dec = new DecompInterface();
        dec.toggleCCode(true);
        dec.openProgram(currentProgram);

        for (String needle : NEEDLES) {
            println("================ NEEDLE: " + needle);
            List<Address> hits = findAll(needle.getBytes("US-ASCII"));
            if (hits.isEmpty()) { println("  (not found in memory)"); continue; }
            for (Address hit : hits) {
                println("  string @ " + hit);
                Set<Function> fns = new LinkedHashSet<>();
                ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(hit);
                while (it.hasNext()) {
                    Reference r = it.next();
                    println("    ref " + r.getReferenceType() + " from " + r.getFromAddress());
                    Function f = getFunctionContaining(r.getFromAddress());
                    if (f != null) fns.add(f);
                }
                for (Function f : fns) {
                    println("---- FUNCTION " + f.getName() + " @ " + f.getEntryPoint() + " ----");
                    DecompileResults res = dec.decompileFunction(f, 120, monitor);
                    if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
                        println(res.getDecompiledFunction().getC());
                    else
                        println("  decompile failed: " + (res == null ? "null" : res.getErrorMessage()));
                }
            }
        }
        dec.dispose();
    }

    List<Address> findAll(byte[] pat) throws Exception {
        List<Address> out = new ArrayList<>();
        Address a = currentProgram.getMinAddress();
        while (a != null) {
            Address h = currentProgram.getMemory().findBytes(a, pat, null, true, monitor);
            if (h == null) break;
            out.add(h);
            a = h.add(1);
            if (out.size() >= 12) break;
        }
        return out;
    }
}
