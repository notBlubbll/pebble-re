// Find a string in memory and list references to it (and their functions).
// usage: XrefsStr.java <text>
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.*;
import java.util.*;

public class XrefsStr extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            println("USAGE XrefsStr.java <text>");
            return;
        }
        byte[] pat = args[0].getBytes("UTF-8");
        List<Address> hits = new ArrayList<>();
        Address a = currentProgram.getMinAddress();
        while (hits.size() < 8) {
            Address h = currentProgram.getMemory().findBytes(a, pat, null, true, monitor);
            if (h == null) break;
            hits.add(h);
            a = h.add(1);
        }
        if (hits.isEmpty()) {
            println("NOTFOUND \"" + args[0] + "\"");
            return;
        }
        for (Address hit : hits) {
            println("STRING \"" + args[0] + "\" @ " + hit);
            int n = 0;
            ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(hit);
            while (it.hasNext()) {
                Reference r = it.next();
                Function f = getFunctionContaining(r.getFromAddress());
                println("REF " + r.getReferenceType() + " from " + r.getFromAddress()
                    + (f != null ? " in " + f.getName() + " @ " + f.getEntryPoint() : " (no function)"));
                n++;
            }
            println("TOTAL " + n);
        }
    }
}
