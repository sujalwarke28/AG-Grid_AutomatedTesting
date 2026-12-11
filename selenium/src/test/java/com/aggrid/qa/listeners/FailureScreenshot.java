package com.aggrid.qa.listeners;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.utilities.ScreenshotUtility;
import org.openqa.selenium.WebDriver;
import org.testng.ITestResult;

import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * The single place a failure screenshot is captured.
 *
 * <p>Both {@link ScreenshotListener} and {@link ExtentReportListener} need the
 * screenshot of a failing test: one to leave a PNG on disk, the other to embed
 * it in the HTML report. They used to cooperate by running in a fixed order --
 * ScreenshotListener captured and recorded the path on the {@link ITestResult},
 * ExtentReportListener read that path back.
 *
 * <p>That was a defect. TestNG does not guarantee the order in which it invokes
 * listeners declared in a suite XML, whatever order they are written in, so
 * ExtentReportListener could read the attribute before it had been set. It then
 * returned silently and the report was published with the failure described but
 * no image attached. The bug stayed hidden because the suites pass, so the
 * failure path never ran.
 *
 * <p>The fix is to remove the ordering assumption rather than to try to enforce
 * it. {@link #ensureCaptured(ITestResult)} is idempotent: whichever listener
 * reaches it first takes the screenshot, the other is handed the same path.
 * Capturing twice would also write two PNGs for one failure, which this
 * prevents.
 */
final class FailureScreenshot {

    /** Where the path is recorded, so the second caller reuses the first capture. */
    static final String ATTRIBUTE = "screenshot";

    private FailureScreenshot() {
    }

    /**
     * Captures the screenshot for a failing test, or returns the one already
     * captured for it.
     *
     * @return the PNG's absolute path, or {@code null} if nothing could be
     *         captured -- no live driver, or a capture that failed. A missing
     *         diagnostic must never replace the real test failure, so this
     *         reports rather than throws.
     */
    static Path ensureCaptured(ITestResult result) {
        Object existing = result.getAttribute(ATTRIBUTE);
        if (existing instanceof String alreadyCaptured) {
            return Paths.get(alreadyCaptured);
        }

        if (!(result.getInstance() instanceof BaseTest test)) {
            return null;
        }
        WebDriver driver = test.driver();
        if (driver == null) {
            System.err.println("[screenshot] no live driver for "
                    + result.getMethod().getMethodName() + "; nothing captured");
            return null;
        }

        String name = result.getTestClass().getRealClass().getSimpleName()
                + "." + result.getMethod().getMethodName();
        Path file = ScreenshotUtility.capture(driver, test.configuration().screenshotDirectory(), name);
        if (file == null) {
            return null;
        }
        Path absolute = file.toAbsolutePath();
        // Recorded so the other listener reuses this capture instead of taking
        // a second one, and so the summary report can cite it.
        result.setAttribute(ATTRIBUTE, absolute.toString());
        return absolute;
    }
}
