// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.util.*;

public class Dump5 extends GhidraScript {
    public void run() throws Exception {
        String[] addrs = { "140a5ffb6", "140a5f7ed", "140a5fb6f" };
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        Set<Function> done = new HashSet<>();
        for (String a : addrs) {
            Address ad = sp.getAddress(a);
            Function f = getFunctionContaining(ad);
            println("==== " + a + " in " + (f == null ? "no function" : f.getName() + " @ " + f.getEntryPoint()));
            if (f == null || !done.add(f)) continue;
            DecompileResults res = dec.decompileFunction(f, 120, monitor);
            if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
                println(res.getDecompiledFunction().getC());
            else println("  fail " + (res == null ? "" : res.getErrorMessage()));
            // callees that look like field parsers
            Set<Function> callees = f.getCalledFunctions(monitor);
            println("  callees: " + callees.size());
            int n = 0;
            for (Function g : callees) {
                if (n++ >= 8) break;
                println("  ---- callee " + g.getName() + " @ " + g.getEntryPoint());
                DecompileResults r2 = dec.decompileFunction(g, 90, monitor);
                if (r2 != null && r2.decompileCompleted() && r2.getDecompiledFunction() != null)
                    println(r2.getDecompiledFunction().getC());
            }
        }
        dec.dispose();
    }
}
