// List functions whose name matches a regex (case-insensitive, substring match).
// usage: FuncsLike.java <regex>
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import java.util.regex.*;

public class FuncsLike extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            println("USAGE FuncsLike.java <regex>");
            return;
        }
        Pattern p = Pattern.compile(args[0], Pattern.CASE_INSENSITIVE);
        int n = 0;
        FunctionIterator it = currentProgram.getFunctionManager().getFunctions(true);
        while (it.hasNext()) {
            Function f = it.next();
            String name = f.getName();
            if (p.matcher(name).find()) {
                println("FUNC " + f.getEntryPoint() + " " + name);
                if (++n >= 200) {
                    println("LIMIT 200");
                    break;
                }
            }
        }
        println("TOTAL " + n);
    }
}
