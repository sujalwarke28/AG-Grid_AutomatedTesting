package com.aggrid.qa.listeners;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.utilities.TestLog;
import com.aventstack.extentreports.ExtentReports;
import com.aventstack.extentreports.ExtentTest;
import com.aventstack.extentreports.Status;
import com.aventstack.extentreports.reporter.ExtentSparkReporter;
import com.aventstack.extentreports.reporter.configuration.Theme;
import org.testng.ISuite;
import org.testng.ISuiteListener;
import org.testng.ITestContext;
import org.testng.ITestListener;
import org.testng.ITestResult;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * Builds the Extent HTML report as the suite runs.
 *
 * <p>Surefire already writes JUnit XML, which Jenkins consumes, but XML is for
 * machines. This produces the report a person reads: a dashboard, one entry per
 * test with its duration and its log lines, the skip reason written out in
 * full, and the failure screenshot embedded in the test that produced it.
 *
 * <p>Registered in the suite XML rather than in {@code pom.xml} so that the
 * three listeners are declared in one place and their order is visible.
 *
 * <p>{@link ThreadLocal} holds the test in progress. The regression suite runs
 * sequentially today, but a listener that breaks the moment someone sets
 * {@code parallel="methods"} is a trap, and the cost of avoiding it is one
 * field.
 */
public class ExtentReportListener implements ISuiteListener, ITestListener {

    private static final DateTimeFormatter HUMAN =
            DateTimeFormatter.ofPattern("d MMMM yyyy, HH:mm:ss");

    private static final ThreadLocal<ExtentTest> CURRENT = new ThreadLocal<>();

    private ExtentReports extent;
    private Path reportFile;

    // ---------------------------------------------------------------- suite

    @Override
    public void onStart(ISuite suite) {
        Path directory = Paths.get("..", "reports", "selenium", "extent").normalize();
        reportFile = directory.resolve("index.html");
        try {
            Files.createDirectories(directory);
        } catch (Exception e) {
            System.err.println("[extent] cannot create " + directory + ": " + e);
        }

        TestLog.init(Paths.get("..", "reports", "selenium", "logs").normalize());

        ExtentSparkReporter spark = new ExtentSparkReporter(reportFile.toFile());
        spark.config().setTheme(Theme.STANDARD);
        spark.config().setDocumentTitle("AG Grid — Test Execution Report");
        spark.config().setReportName("AG Grid Automated Testing Framework"
                + " — Selenium / TestNG");
        spark.config().setTimeStampFormat("d MMM yyyy HH:mm:ss");

        extent = new ExtentReports();
        extent.attachReporter(spark);

        // Environment metadata. An execution report that does not say what it
        // ran against cannot be reproduced from.
        String target = System.getProperty("target", "unknown");
        extent.setSystemInfo("Suite", suite.getName());
        extent.setSystemInfo("Target", target);
        extent.setSystemInfo("Application under test", "AG Grid 36.3.0");
        extent.setSystemInfo("Browser", "Google Chrome");
        extent.setSystemInfo("Headless",
                String.valueOf(Configuration.get().headless()));
        extent.setSystemInfo("Framework", "Selenium 4 + TestNG, Page Object Model");
        extent.setSystemInfo("Java", System.getProperty("java.version"));
        extent.setSystemInfo("Operating system", System.getProperty("os.name")
                + " " + System.getProperty("os.version")
                + " (" + System.getProperty("os.arch") + ")");
        extent.setSystemInfo("Executed", LocalDateTime.now().format(HUMAN));

        // Every TestLog message now also lands on the test it belongs to.
        TestLog.attachSink((level, message) -> {
            ExtentTest test = CURRENT.get();
            if (test == null) {
                return;
            }
            switch (level) {
                case ERROR -> test.log(Status.WARNING, message);
                case WARN -> test.log(Status.WARNING, message);
                default -> test.log(Status.INFO, message);
            }
        });

        TestLog.info("Suite '" + suite.getName() + "' starting against target '"
                + target + "'");
    }

    @Override
    public void onFinish(ISuite suite) {
        TestLog.attachSink(null);
        if (extent != null) {
            extent.flush();
            System.out.println("[extent] report written to "
                    + reportFile.toAbsolutePath());
        }
    }

    // ----------------------------------------------------------------- test

    @Override
    public void onTestStart(ITestResult result) {
        String className = result.getTestClass().getRealClass().getSimpleName();
        ExtentTest test = extent
                .createTest(className + " :: " + result.getMethod().getMethodName())
                .assignCategory(className);

        String description = result.getMethod().getDescription();
        if (description != null && !description.isBlank()) {
            test.info(description);
        }
        CURRENT.set(test);
    }

    @Override
    public void onTestSuccess(ITestResult result) {
        ExtentTest test = CURRENT.get();
        if (test != null) {
            test.log(Status.PASS, "Passed in " + duration(result));
        }
        CURRENT.remove();
    }

    @Override
    public void onTestFailure(ITestResult result) {
        ExtentTest test = CURRENT.get();
        if (test != null) {
            Throwable error = result.getThrowable();
            test.log(Status.FAIL, "Failed after " + duration(result));
            if (error != null) {
                test.fail(error);
            }
            attachScreenshot(test, result);
        }
        CURRENT.remove();
    }

    @Override
    public void onTestSkipped(ITestResult result) {
        ExtentTest test = CURRENT.get();
        if (test != null) {
            Throwable error = result.getThrowable();
            // The skip reason is the point of a skip. A report that shows
            // "skipped" without saying why is indistinguishable from a silent
            // pass, which this project treats as a reporting defect.
            test.log(Status.SKIP, error != null && error.getMessage() != null
                    ? error.getMessage()
                    : "Skipped without a stated reason");
        }
        CURRENT.remove();
    }

    @Override
    public void onFinish(ITestContext context) {
        // Flushing happens once per suite, in onFinish(ISuite).
    }

    // ------------------------------------------------------------- helpers

    private void attachScreenshot(ExtentTest test, ITestResult result) {
        // Captures it here if ScreenshotListener has not already done so. This
        // listener must not depend on that one having run first: TestNG does
        // not guarantee the order of listeners declared in a suite XML, and
        // relying on it previously meant the report was published with the
        // failure described but no image attached. See FailureScreenshot.
        Path path = FailureScreenshot.ensureCaptured(result);
        if (path == null) {
            test.log(Status.INFO, "No screenshot could be captured for this failure.");
            return;
        }
        try {
            // Relative to the report, so the HTML stays portable if the
            // reports directory is copied or archived by Jenkins.
            Path from = reportFile.toAbsolutePath().getParent();
            String relative = from.relativize(path).toString();
            test.addScreenCaptureFromPath(relative);
        } catch (Exception e) {
            test.log(Status.INFO, "Screenshot captured at " + path
                    + " (could not be embedded: " + e.getMessage() + ")");
        }
    }

    private String duration(ITestResult result) {
        long millis = result.getEndMillis() - result.getStartMillis();
        if (millis < 1000) {
            return millis + " ms";
        }
        return String.format("%.1f s", Duration.ofMillis(millis).toMillis() / 1000.0);
    }

    /** Lets {@link BaseTest} add a step to the test in progress, if any. */
    public static void step(String message) {
        ExtentTest test = CURRENT.get();
        if (test != null) {
            test.log(Status.INFO, message);
        }
    }
}
