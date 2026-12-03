package cores;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Collections;
import tau.smlab.syntech.bddgenerator.BDDGenerator;
import tau.smlab.syntech.bddgenerator.BDDGenerator.TraceInfo;
import tau.smlab.syntech.cores.domainagnostic.AbstractDdmin;
import tau.smlab.syntech.cores.util.RealizabilityCheck;
import tau.smlab.syntech.gameinput.model.GameInput;
import tau.smlab.syntech.gameinputtrans.TranslationProvider;
import tau.smlab.syntech.gamemodel.GameModel;
import tau.smlab.syntech.gamemodel.util.SysTraceInfoBuilder;
import tau.smlab.syntech.gamemodel.util.TraceIdentifier;
import tau.smlab.syntech.jtlv.BDDPackage;
import tau.smlab.syntech.jtlv.Env;
import tau.smlab.syntech.jtlv.BDDPackage.BBDPackageVersion;
import tau.smlab.syntech.spectragameinput.SpectraInputProviderNoIDE;
import tau.smlab.syntech.cores.AllUnrealizebleCores;

public class ExploreAllCores {
    /*
    public static void main(String[] args) throws Exception {
        Optional<Pair<String, Boolean>> parsedArgs = parseArgs(args);
        if (parsedArgs.isEmpty()) {
            System.exit(-1);
        } else {
            String specPath = (String)((Pair)parsedArgs.get()).getFirst();
            boolean isJTLV = (Boolean)((Pair)parsedArgs.get()).getSecond();
            if (isJTLV) {
                BDDPackage.setCurrPackage(BDDPackage.JTLV, BBDPackageVersion.DEFAULT);
                RealizabilityCheck.useCUDD = false;
            } else {
                BDDPackage.setCurrPackage(BDDPackage.CUDD, BBDPackageVersion.CUDD_3_0);
                RealizabilityCheck.useCUDD = true;
            }

            Env.enableReorder();
            SpectraInputProviderNoIDE sip = new SpectraInputProviderNoIDE();
            GameInput gi = sip.getGameInput(specPath);
            TranslationProvider.translate(gi);
            GameModel m = BDDGenerator.generateGameModel(gi, TraceInfo.ALL);
            final SysTraceInfoBuilder builder = new SysTraceInfoBuilder(m);
            List<Integer> result = new ArrayList();
            AbstractDdmin<Integer> ucmin = new AbstractDdmin<Integer>() {
                public boolean check(List<Integer> part) {
                    return !RealizabilityCheck.isRealizable(builder.build(part));
                }
            };
            result.addAll(ucmin.minimize(builder.getTraceList()));
            System.out.println("Found unrealizable core with " + result.size() + " elements, at lines " + TraceIdentifier.formatLines(result) + ".");

            printAllCores(m, false, builder);
        }
    }
    */

    private static void printAllCores(GameModel gm, boolean quickCore, SysTraceInfoBuilder builder) {
        TraceIdentifier ti = new TraceIdentifier(gm);
        AllUnrealizebleCores all = new AllUnrealizebleCores(gm, quickCore);

        all.computeAllCores(builder.getTraceList());
        List<List<Integer>> allCores = all.getCoreData().getAllCores();

        System.out.println("\nFinal results:\n");
        for (List<Integer> c : allCores) {
            Collections.sort(c);
            System.out.println("Core #" + (allCores.indexOf(c) + 1)
                    + " at lines " + TraceIdentifier.formatLines(c) + " is");
            writeSpecElements(c, ti);
            System.out.println("");
        }
    }

    static private void writeSpecElements(List<Integer> elems, TraceIdentifier ti) {
        try {
            for (Integer b : elems) {
                System.out.println(ti.formatMarked(b));
            }
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    private static boolean isFilePath(String string) {
        return true;
    }

    private static Optional<Pair<String, Boolean>> parseArgs(String[] args) {
        if (args.length == 0) {
            System.out.println("Program usage: java -jar spectra_all_unrealizable_cores.jar <file-path> [--jtlv]");
            return Optional.empty();
        } else {
            String filePath = null;
            boolean isJTLV = false;
            if (isFilePath(args[0])) {
                filePath = args[0];
            }

            if (filePath == null) {
                System.out.println("No file path provided.");
                return Optional.empty();
            } else {
                if (args.length > 1 && args[1].equals("--jtlv")) {
                    isJTLV = true;
                }

                Pair<String, Boolean> ret = new Pair<>(filePath, isJTLV);
                return Optional.of(ret);
            }
        }
    }
}
