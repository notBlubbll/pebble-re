// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class Dump4 extends GhidraScript {
    public void run() throws Exception {
        String[] addrs = { "141f21255", "141f29d20", "141f28f1f" };
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        for (String a : addrs) {
            Address target = sp.getAddress(a);
            println("================ ADDR: " + a);
            Set<Function> fns = new LinkedHashSet<>();
            InstructionIterator ii = currentProgram.getListing().getInstructions(true);
            int seen = 0;
            while (ii.hasNext()) {
                Instruction ins = ii.next();
                if ((++seen & 0xFFFFF) == 0) println("  scanned " + seen);
                for (int op = 0; op < ins.getNumOperands(); op++) {
                    for (Reference r : ins.getOperandReferences(op)) {
                        if (r.getToAddress().equals(target)) {
                            Function f = getFunctionContaining(ins.getAddress());
                            println("  hit " + ins.getAddress() + (f != null ? " in " + f.getName() : ""));
                            if (f != null) fns.add(f);
                        }
                    }
                }
            }
            int n = 0;
            for (Function f : fns) {
                if (n++ >= 2) break;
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
