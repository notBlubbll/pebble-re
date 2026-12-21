// List references to an address, with the containing function of each source.
// usage: Xrefs.java <addr>
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.*;

public class Xrefs extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            println("USAGE Xrefs.java <addr>");
            return;
        }
        Address a = toAddr(Long.parseUnsignedLong(args[0].replaceFirst("^0[xX]", ""), 16));
        Function self = getFunctionContaining(a);
        println("TARGET " + a + (self != null ? " in " + self.getName() + " @ " + self.getEntryPoint() : " (no function)"));
        int n = 0;
        ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(a);
        while (it.hasNext()) {
            Reference r = it.next();
            Address from = r.getFromAddress();
            Function f = getFunctionContaining(from);
            println("REF " + r.getReferenceType() + " from " + from
                + (f != null ? " in " + f.getName() + " @ " + f.getEntryPoint() : " (no function)"));
            n++;
        }
        println("TOTAL " + n);
    }
}
