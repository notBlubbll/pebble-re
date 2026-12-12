// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class Dump7 extends GhidraScript {
    public void run() throws Exception {
        Address tgt = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress("140447460");
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        Set<Function> fns = new LinkedHashSet<>();
        ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(tgt);
        while (it.hasNext()) {
            Reference r = it.next();
            Function f = getFunctionContaining(r.getFromAddress());
            println("caller " + r.getFromAddress() + (f != null ? " in " + f.getName() : ""));
            if (f != null) fns.add(f);
        }
        for (Function f : fns) {
            println("==== " + f.getName() + " @ " + f.getEntryPoint());
            DecompileResults res = dec.decompileFunction(f, 180, monitor);
            if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null) {
                String c = res.getDecompiledFunction().getC();
                int i = c.indexOf("case 0:");
                if (i < 0) i = 0;
                println(c.substring(Math.max(0, i - 900), Math.min(c.length(), i + 5000)));
            }
        }
        dec.dispose();
    }
}
