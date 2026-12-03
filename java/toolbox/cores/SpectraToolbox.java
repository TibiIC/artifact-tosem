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


public class SpectraToolbox {

    static void main() {
        System.out.println("Spectra Toolbox");
    }

    public static String exploreAllCores(String[] args) throws Exception {
        SilenceHelper.silence();
        try {
            StringBuilder output = new StringBuilder();

            Optional<Pair<String, Boolean>> parsedArgs = parseArgs(args, output);
            if (parsedArgs.isEmpty()) {
                // Instead of System.exit, just return output so Python side knows failure
                return output.toString();
            } else {
                String specPath = parsedArgs.get().getFirst();
                boolean isJTLV = parsedArgs.get().getSecond();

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

                printAllCores(m, false, builder, output);
            }

            return output.toString();
        } finally {
            SilenceHelper.restore();
        }
    }

    private static void printAllCores(GameModel gm, boolean quickCore, SysTraceInfoBuilder builder, StringBuilder output) {
        TraceIdentifier ti = new TraceIdentifier(gm);
        AllUnrealizebleCores all = new AllUnrealizebleCores(gm, quickCore);

        all.computeAllCores(builder.getTraceList());
        List<List<Integer>> allCores = all.getCoreData().getAllCores();

        output.append("\nFinal results:\n\n");
        for (List<Integer> c : allCores) {
            Collections.sort(c);
            output.append("Core #").append(allCores.indexOf(c) + 1)
                    .append(" at lines ").append(TraceIdentifier.formatLines(c))
                    .append(" is\n");
            writeSpecElements(c, ti, output);
            output.append("\n");
        }
    }

    static private void writeSpecElements(List<Integer> elems, TraceIdentifier ti, StringBuilder output) {
        try {
            for (Integer b : elems) {
                output.append(ti.formatMarked(b)).append("\n");
            }
        } catch (Exception e) {
            // Append stack trace to output string
            output.append("Exception: ").append(e.toString()).append("\n");
            for (StackTraceElement el : e.getStackTrace()) {
                output.append("\tat ").append(el.toString()).append("\n");
            }
        }
    }

    private static boolean isFilePath(String string) {
        // Keep your original logic or simply return true here
        return true;
    }

    private static Optional<Pair<String, Boolean>> parseArgs(String[] args, StringBuilder output) {
        if (args.length == 0) {
            output.append("Program usage: java -jar spectra_all_unrealizable_cores.jar <file-path> [--jtlv]\n");
            return Optional.empty();
        } else {
            String filePath = null;
            boolean isJTLV = false;
            if (isFilePath(args[0])) {
                filePath = args[0];
            }

            if (filePath == null) {
                output.append("No file path provided.\n");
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