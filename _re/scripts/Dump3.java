// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class Dump3 extends GhidraScript {
    public void run() throws Exception {
        String[] addrs = { "141f21255", "141f28f1f", "141f29d20" }; // hello, reconnect, welcome
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        for (String a : addrs) {
            Address hit = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(a);
            println("================ ADDR: " + a + " bytes=" + hit.toString());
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
                if (n++ >= 3) break;
                println("---- FUNCTION " + f.getName() + " @ " + f.getEntryPoint() + " ----");
                DecompileResults res = dec.decompileFunction(f, 90, monitor);
                if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
                    println(res.getDecompiledFunction().getC());
                else println("  fail");
            }
        }
        dec.dispose();
    }
}
