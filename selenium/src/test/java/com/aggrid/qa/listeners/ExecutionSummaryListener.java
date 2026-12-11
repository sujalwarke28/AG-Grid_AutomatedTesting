package com.aggrid.qa.listeners;

import org.testng.IReporter;
import org.testng.ISuite;
import org.testng.ITestContext;
import org.testng.ITestResult;
import org.testng.xml.XmlSuite;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/**
 * Writes the execution summary the project has to present: totals, duration,
 * and a description of every failure and every skip.
 *
 * <p>Produces two artefacts under {@code reports/selenium/}:
 * <ul>
 *   <li>{@code execution-summary.txt} — readable at a glance and in Jenkins' console</li>
 *   <li>{@code execution-summary.json} — machine readable, for the pipeline summary stage</li>
 * </ul>
 *
 * <p>Every figure here comes from TestNG's own result sets. Nothing is
 * estimated and nothing is written unless the run actually produced it, so a
 * suite that crashes before finishing produces no summary rather than a
 * misleadingly complete one.
 */
public class ExecutionSummaryListener implements IReporter {

    private record Outcome(String testClass, String method, String status,
                           long durationMillis, String detail, String screenshot) {
    }

    @Override
    public void generateReport(List<XmlSuite> xmlSuites, List<ISuite> suites, String outputDirectory) {
        List<Outcome> outcomes = new ArrayList<>();
        int passed = 0;
        int failed = 0;
        int skipped = 0;
        long earliestStart = Long.MAX_VALUE;
        long latestEnd = Long.MIN_VALUE;

        for (ISuite suite : suites) {
            for (ITestContext context : suite.getResults().values()
                    .stream().map(r -> r.getTestContext()).toList()) {

                passed  += context.getPassedTests().size();
                failed  += context.getFailedTests().size();
                skipped += context.getSkippedTests().size();

                collect(outcomes, context.getPassedTests().getAllResults(), "PASSED");
                collect(outcomes, context.getFailedTests().getAllResults(), "FAILED");
                collect(outcomes, context.getSkippedTests().getAllResults(), "SKIPPED");

                earliestStart = Math.min(earliestStart, context.getStartDate().getTime());
                latestEnd = Math.max(latestEnd, context.getEndDate().getTime());
            }
        }

        long durationMillis = (latestEnd > earliestStart) ? latestEnd - earliestStart : 0;
        int total = passed + failed + skipped;

        Path directory = Paths.get(System.getProperty("summary.dir", "../reports/selenium"));
        try {
            Files.createDirectories(directory);
            writeText(directory.resolve("execution-summary.txt"),
                    outcomes, total, passed, failed, skipped, durationMillis);
            writeJson(directory.resolve("execution-summary.json"),
                    outcomes, total, passed, failed, skipped, durationMillis);
        } catch (IOException e) {
            System.err.println("[summary] could not write the execution summary: " + e);
        }

        printConsoleSummary(outcomes, total, passed, failed, skipped, durationMillis);
    }

    private void collect(List<Outcome> target, Set<ITestResult> results, String status) {
        for (ITestResult result : results) {
            Throwable error = result.getThrowable();
            String detail = error == null ? "" : firstLine(error);
            // Reading the attribute is safe here, unlike in the two per-test
            // listeners: collect() runs at suite finish, by which point every
            // onTestFailure has returned and the path is recorded. Nothing is
            // captured here, so a listener-ordering assumption is not in play.
            Object screenshot = result.getAttribute(FailureScreenshot.ATTRIBUTE);
            target.add(new Outcome(
                    result.getTestClass().getRealClass().getSimpleName(),
                    result.getMethod().getMethodName(),
                    status,
                    result.getEndMillis() - result.getStartMillis(),
                    detail,
                    screenshot == null ? "" : screenshot.toString()));
        }
    }

    private String firstLine(Throwable error) {
        String message = error.getMessage();
        if (message == null || message.isBlank()) {
            return error.getClass().getSimpleName();
        }
        String single = message.replaceAll("\\s+", " ").trim();
        return single.length() > 400 ? single.substring(0, 400) + " ..." : single;
    }

    // -------------------------------------------------------------- reporting

    private void printConsoleSummary(List<Outcome> outcomes, int total, int passed,
                                     int failed, int skipped, long durationMillis) {
        System.out.println();
        System.out.println("=".repeat(74));
        System.out.println("  SELENIUM EXECUTION SUMMARY");
        System.out.println("=".repeat(74));
        System.out.printf("  Target          : %s%n", System.getProperty("target", "remote"));
        System.out.printf("  Total tests     : %d%n", total);
        System.out.printf("  Passed          : %d%n", passed);
        System.out.printf("  Failed          : %d%n", failed);
        System.out.printf("  Skipped         : %d%n", skipped);
        System.out.printf("  Duration        : %s%n", humanDuration(durationMillis));
        System.out.println("-".repeat(74));

        for (Outcome outcome : outcomes) {
            if (outcome.status().equals("FAILED") || outcome.status().equals("SKIPPED")) {
                System.out.printf("  [%s] %s.%s%n",
                        outcome.status(), outcome.testClass(), outcome.method());
                if (!outcome.detail().isBlank()) {
                    System.out.printf("          %s%n", outcome.detail());
                }
                if (!outcome.screenshot().isBlank()) {
                    System.out.printf("          screenshot: %s%n", outcome.screenshot());
                }
            }
        }
        System.out.println("=".repeat(74));
    }

    private void writeText(Path file, List<Outcome> outcomes, int total, int passed,
                           int failed, int skipped, long durationMillis) throws IOException {
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(file))) {
            out.println("AG GRID SELENIUM SUITE -- EXECUTION SUMMARY");
            out.println("Generated: " + java.time.ZonedDateTime.now());
            out.println("Target   : " + System.getProperty("target", "remote"));
            out.println();
            out.printf("Total   : %d%n", total);
            out.printf("Passed  : %d%n", passed);
            out.printf("Failed  : %d%n", failed);
            out.printf("Skipped : %d%n", skipped);
            out.printf("Duration: %s%n", humanDuration(durationMillis));
            out.println();
            out.println("PER-TEST RESULTS");
            out.println("-".repeat(74));
            for (Outcome outcome : outcomes) {
                out.printf("%-8s %-26s %-42s %6d ms%n", outcome.status(),
                        outcome.testClass(), outcome.method(), outcome.durationMillis());
                if (!outcome.detail().isBlank()) {
                    out.println("         reason: " + outcome.detail());
                }
                if (!outcome.screenshot().isBlank()) {
                    out.println("         screenshot: " + outcome.screenshot());
                }
            }
        }
    }

    private void writeJson(Path file, List<Outcome> outcomes, int total, int passed,
                           int failed, int skipped, long durationMillis) throws IOException {
        StringBuilder json = new StringBuilder();
        json.append("{\n");
        json.append("  \"module\": \"selenium\",\n");
        json.append("  \"target\": \"").append(escape(System.getProperty("target", "remote"))).append("\",\n");
        json.append("  \"generatedAt\": \"").append(java.time.ZonedDateTime.now()).append("\",\n");
        json.append("  \"total\": ").append(total).append(",\n");
        json.append("  \"passed\": ").append(passed).append(",\n");
        json.append("  \"failed\": ").append(failed).append(",\n");
        json.append("  \"skipped\": ").append(skipped).append(",\n");
        json.append("  \"durationMillis\": ").append(durationMillis).append(",\n");
        json.append("  \"tests\": [\n");
        for (int i = 0; i < outcomes.size(); i++) {
            Outcome o = outcomes.get(i);
            json.append("    {\"class\": \"").append(escape(o.testClass()))
                .append("\", \"method\": \"").append(escape(o.method()))
                .append("\", \"status\": \"").append(o.status())
                .append("\", \"durationMillis\": ").append(o.durationMillis())
                .append(", \"detail\": \"").append(escape(o.detail()))
                .append("\", \"screenshot\": \"").append(escape(o.screenshot()))
                .append("\"}");
            json.append(i < outcomes.size() - 1 ? ",\n" : "\n");
        }
        json.append("  ]\n}\n");
        Files.writeString(file, json.toString());
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"")
                    .replace("\n", " ").replace("\r", " ").replace("\t", " ");
    }

    private static String humanDuration(long millis) {
        Duration duration = Duration.ofMillis(millis);
        return String.format("%d min %d.%03d s",
                duration.toMinutes(), duration.toSecondsPart(), duration.toMillisPart());
    }
}
