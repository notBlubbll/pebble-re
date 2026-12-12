// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class Dump6 extends GhidraScript {
    public void run() throws Exception {
        Address tgt = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress("140a5f400");
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        Set<Function> fns = new LinkedHashSet<>();
        ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(tgt);
        while (it.hasNext()) {
            Reference r = it.next();
            Function f = getFunctionContaining(r.getFromAddress());
            println("caller ref " + r.getReferenceType() + " " + r.getFromAddress() + (f != null ? " in " + f.getName() : ""));
            if (f != null) fns.add(f);
        }
        for (Function f : fns) {
            println("==== FUNCTION " + f.getName() + " @ " + f.getEntryPoint());
            DecompileResults res = dec.decompileFunction(f, 180, monitor);
            if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null) {
                String c = res.getDecompiledFunction().getC();
                // print only the region around case 0 / welcome
                int i = c.indexOf("case 0:");
                if (i < 0) i = 0;
                int lo = Math.max(0, i - 1200);
                int hi = Math.min(c.length(), i + 6000);
                println(c.substring(lo, hi));
            }
        }
        dec.dispose();
    }
}
