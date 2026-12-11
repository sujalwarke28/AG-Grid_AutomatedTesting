package com.aggrid.qa.listeners;

import org.testng.ITestListener;
import org.testng.ITestResult;

/**
 * Captures a screenshot of the browser at the moment a test fails.
 *
 * <p>Runs on failure only. Capturing on success would produce hundreds of
 * images nobody looks at, and on a disk-constrained machine that cost is real.
 *
 * <p>The capture itself lives in {@link FailureScreenshot} because
 * {@link ExtentReportListener} needs the same image to embed in the HTML
 * report. Neither listener depends on the other having run first; see that
 * class for why that mattered.
 */
public class ScreenshotListener implements ITestListener {

    @Override
    public void onTestFailure(ITestResult result) {
        // A null return means nothing could be captured, and ensureCaptured has
        // already said why on stderr. There is nothing further to do here: the
        // test failure itself is what must reach the report.
        FailureScreenshot.ensureCaptured(result);
    }
}
