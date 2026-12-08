package com.aggrid.qa.utilities;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.function.BiConsumer;

/**
 * The suite's logging facility.
 *
 * <p>Before this existed the framework printed diagnostics with
 * {@code System.out}, which meant nothing survived the run: console output in
 * Jenkins scrolls away and is not archived as an artefact. Every message now
 * goes to three places at once:
 *
 * <ol>
 *   <li>the console, so a developer watching a run still sees it;</li>
 *   <li>a timestamped file under {@code reports/selenium/logs/}, which Jenkins
 *       archives, so a finished build can be diagnosed afterwards;</li>
 *   <li>an optional sink, which {@code ExtentReportListener} uses to place the
 *       message inside the HTML report on the test it belongs to.</li>
 * </ol>
 *
 * <p>The sink is a {@link BiConsumer} rather than a direct reference to the
 * listener so that {@code main} does not depend on {@code test}: the page
 * objects can log without knowing that Extent exists.
 */
public final class TestLog {

    public enum Level { INFO, WARN, ERROR }

    private static final DateTimeFormatter STAMP = DateTimeFormatter.ofPattern("HH:mm:ss.SSS");
    private static final DateTimeFormatter FILE_STAMP =
            DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss");

    private static volatile Path logFile;
    private static volatile BiConsumer<Level, String> sink = (level, message) -> { };

    private TestLog() {
    }

    /**
     * Opens the log file for this run. Safe to call more than once; the first
     * call wins, so a second suite in the same JVM appends to the same file
     * rather than starting a new one.
     */
    public static synchronized void init(Path directory) {
        if (logFile != null) {
            return;
        }
        try {
            Files.createDirectories(directory);
            Path file = directory.resolve(
                    "execution-" + LocalDateTime.now().format(FILE_STAMP) + ".log");
            Files.writeString(file,
                    "AG GRID SELENIUM SUITE -- EXECUTION LOG" + System.lineSeparator()
                            + "Started: " + LocalDateTime.now() + System.lineSeparator()
                            + "-".repeat(74) + System.lineSeparator(),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE, StandardOpenOption.TRUNCATE_EXISTING);
            logFile = file;
            System.out.println("[log] writing to " + file.toAbsolutePath());
        } catch (IOException e) {
            // A logging failure must never replace a real test failure.
            System.err.println("[log] could not open a log file: " + e);
        }
    }

    /** Lets the Extent listener receive every message for the test in progress. */
    public static void attachSink(BiConsumer<Level, String> newSink) {
        sink = newSink == null ? (level, message) -> { } : newSink;
    }

    public static void info(String message) {
        write(Level.INFO, message);
    }

    public static void warn(String message) {
        write(Level.WARN, message);
    }

    public static void error(String message) {
        write(Level.ERROR, message);
    }

    /** @return the file being written, or {@code null} if none could be opened. */
    public static Path logFile() {
        return logFile;
    }

    private static void write(Level level, String message) {
        String line = LocalDateTime.now().format(STAMP)
                + "  " + String.format("%-5s", level)
                + "  " + message;

        if (level == Level.ERROR) {
            System.err.println(line);
        } else {
            System.out.println(line);
        }

        Path file = logFile;
        if (file != null) {
            try {
                Files.writeString(file, line + System.lineSeparator(),
                        StandardCharsets.UTF_8, StandardOpenOption.APPEND);
            } catch (IOException e) {
                System.err.println("[log] could not append: " + e);
            }
        }

        try {
            sink.accept(level, message);
        } catch (RuntimeException e) {
            System.err.println("[log] sink rejected a message: " + e);
        }
    }
}
