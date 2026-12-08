package com.aggrid.qa.listeners;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.utilities.ScreenshotUtility;
import org.openqa.selenium.WebDriver;
import org.testng.ITestListener;
import org.testng.ITestResult;

import java.nio.file.Path;

/**
 * Captures a screenshot of the browser at the moment a test fails.
 *
 * <p>Runs on failure only. Capturing on success would produce hundreds of
 * images nobody looks at, and on a disk-constrained machine that cost is real.
 */
public class ScreenshotListener implements ITestListener {

    @Override
    public void onTestFailure(ITestResult result) {
        Object instance = result.getInstance();
        if (!(instance instanceof BaseTest test)) {
            return;
        }
        WebDriver driver = test.driver();
        if (driver == null) {
            System.err.println("[screenshot] no live driver for "
                    + result.getMethod().getMethodName() + "; nothing captured");
            return;
        }
        Path directory = test.configuration().screenshotDirectory();
        String name = result.getTestClass().getRealClass().getSimpleName()
                + "." + result.getMethod().getMethodName();
        Path file = ScreenshotUtility.capture(driver, directory, name);
        if (file != null) {
            // Recorded on the result so the summary report can cite it.
            result.setAttribute("screenshot", file.toAbsolutePath().toString());
        }
    }
}
