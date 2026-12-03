package cores;

import java.io.PrintStream;
import java.io.OutputStream;

public class SilenceHelper {
    private static PrintStream originalOut = System.out;
    private static PrintStream originalErr = System.err;

    public static void silence() {
        System.setOut(new PrintStream(OutputStream.nullOutputStream()));
        System.setErr(new PrintStream(OutputStream.nullOutputStream()));
    }

    public static void restore() {
        System.setOut(originalOut);
        System.setErr(originalErr);
    }
}