package com.aggrid.qa.configuration;

import org.openqa.selenium.Dimension;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;

/**
 * Centralised browser creation.
 *
 * <p>Driver binaries are resolved by Selenium Manager, which ships inside
 * Selenium 4 and matches a chromedriver to the installed Chrome automatically.
 * That is why this project has no WebDriverManager dependency and no
 * chromedriver checked into the repository.
 *
 * <p>Only Chrome is implemented, because Chrome is the browser the project
 * targets. An unknown browser name fails loudly instead of quietly running
 * the tests somewhere unintended.
 */
public final class BrowserFactory {

    private BrowserFactory() {
    }

    public static WebDriver create(Configuration configuration) {
        String browser = configuration.browserName().toLowerCase();
        if (!browser.equals("chrome")) {
            throw new IllegalArgumentException(
                    "Unsupported browser '" + browser + "'. This suite supports 'chrome'.");
        }

        WebDriver driver = new ChromeDriver(chromeOptions(configuration));

        // Page load timeout only. No implicit wait is set anywhere in this
        // project: mixing implicit and explicit waits produces unpredictable
        // timings, and every synchronisation point here is an explicit wait.
        driver.manage().timeouts().pageLoadTimeout(configuration.pageLoadTimeout());
        driver.manage().window().setSize(
                new Dimension(configuration.windowWidth(), configuration.windowHeight()));

        return driver;
    }

    private static ChromeOptions chromeOptions(Configuration configuration) {
        ChromeOptions options = new ChromeOptions();

        if (configuration.headless()) {
            // The modern headless mode shares a rendering path with headed
            // Chrome, which matters for a canvas/virtual-scroll heavy grid.
            options.addArguments("--headless=new");
        }

        // A fixed window size in headless mode decides how many grid rows are
        // rendered, so it must be set explicitly and not left to the default.
        options.addArguments(
                "--window-size=" + configuration.windowWidth() + "," + configuration.windowHeight());

        // Keeps runs reproducible and quiet, and avoids Chrome asking a CI
        // agent questions no one is there to answer.
        options.addArguments(
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-notifications",
                "--disable-popup-blocking",
                "--disable-infobars",
                "--disable-dev-shm-usage",
                "--remote-allow-origins=*");
        options.addArguments("--lang=en-GB");
        options.setExperimentalOption("excludeSwitches", new String[]{"enable-automation"});

        return options;
    }
}
