package com.aggrid.qa.base;

import com.aggrid.qa.configuration.BrowserFactory;
import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.AgGridPage;
import com.aggrid.qa.utilities.WaitUtility;
import org.openqa.selenium.WebDriver;
import com.aggrid.qa.utilities.TestLog;
import org.testng.SkipException;
import org.testng.annotations.AfterClass;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.BeforeMethod;

/**
 * Driver lifecycle and shared setup for every test class.
 *
 * <h2>Lifecycle choice</h2>
 * One browser per test class, not per test method. Starting Chrome costs
 * roughly a second and the grid takes longer still to load, so a per-method
 * browser would multiply the suite's runtime for no isolation benefit that
 * {@link AgGridPage#resetToDefaultState()} does not already provide. State is
 * reset before each method so test order cannot matter.
 *
 * <h2>Unsupported features</h2>
 * {@link #requireFeature(String)} throws {@link SkipException}, so a test for a
 * feature the target does not expose is reported as SKIPPED. That distinction
 * matters: a skipped test is an honest "not verified here", whereas failing it
 * would claim a defect that does not exist, and passing it would claim
 * coverage the run never had.
 */
public abstract class BaseTest {

    protected static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    protected Configuration configuration;
    protected AgGridPage grid;

    /**
     * Available to tests that need to wait on something a page object does not
     * already encapsulate. Deliberately not named {@code wait}: that would
     * clash with {@link Object#wait()}, which is final.
     */
    protected WaitUtility waits;

    @BeforeClass(alwaysRun = true)
    public void startBrowser() {
        configuration = Configuration.get();
        WebDriver driver = BrowserFactory.create(configuration);
        DRIVER.set(driver);

        TestLog.info("Target  : " + configuration.targetName()
                + " (" + configuration.targetDescription() + ")");
        TestLog.info("URL     : " + configuration.applicationUrl());
        TestLog.info("Browser : " + configuration.browserName()
                + (configuration.headless() ? " (headless)" : " (headed)"));

        waits = new WaitUtility(driver, configuration);
        grid = new AgGridPage(driver, configuration);
        grid.open();
        TestLog.info("Grid ready: "
                + grid.body().reportedDataRowCount() + " data rows reported");
    }

    @BeforeMethod(alwaysRun = true)
    public void resetGridState() {
        if (grid != null) {
            grid.resetToDefaultState();
        }
    }

    @AfterMethod(alwaysRun = true)
    public void reportMethodBoundary() {
        // Intentionally empty of cleanup logic: the reset happens before each
        // test so that a failure leaves the browser in its failing state, which
        // is what the failure screenshot needs to capture.
    }

    @AfterClass(alwaysRun = true)
    public void stopBrowser() {
        WebDriver driver = DRIVER.get();
        if (driver != null) {
            driver.quit();
            DRIVER.remove();
        }
    }

    /** Exposed so the screenshot listener can reach the live driver on failure. */
    public WebDriver driver() {
        return DRIVER.get();
    }

    public Configuration configuration() {
        return configuration;
    }

    /**
     * Skips the current test when the configured target does not support a
     * feature.
     *
     * @param feature a key suffix from the properties file, e.g. {@code pagination}
     */
    protected void requireFeature(String feature) {
        if (!configuration.supports(feature)) {
            throw new SkipException("NOT VERIFIED on target '" + configuration.targetName()
                    + "': this target does not provide the '" + feature + "' feature. "
                    + "Run with -Dtarget=local to verify it.");
        }
    }

    /** Skips when a feature is configured as present but is not actually live in the DOM. */
    protected void requireAvailable(boolean available, String what) {
        if (!available) {
            throw new SkipException("NOT VERIFIED on target '" + configuration.targetName()
                    + "': " + what + " is not available in the rendered page.");
        }
    }
}
