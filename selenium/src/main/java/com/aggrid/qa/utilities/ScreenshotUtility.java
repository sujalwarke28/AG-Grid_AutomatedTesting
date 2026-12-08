package com.aggrid.qa.utilities;

import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

/**
 * Captures a PNG when a test fails, so a failure can be diagnosed after the
 * fact instead of only re-run.
 *
 * <p>A capture failure is reported and swallowed deliberately — and only here.
 * Losing a diagnostic screenshot must not replace the real test failure with a
 * less informative one, which would hide the actual defect.
 */
public final class ScreenshotUtility {

    private static final DateTimeFormatter STAMP =
            DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss-SSS");

    private ScreenshotUtility() {
    }

    /** @return the written file, or {@code null} if nothing could be captured. */
    public static Path capture(WebDriver driver, Path directory, String testName) {
        if (!(driver instanceof TakesScreenshot camera)) {
            TestLog.warn("Screenshot: driver cannot take screenshots; skipping " + testName);
            return null;
        }
        try {
            Files.createDirectories(directory);
            String fileName = sanitise(testName) + "_" + LocalDateTime.now().format(STAMP) + ".png";
            Path destination = directory.resolve(fileName);
            Files.write(destination, camera.getScreenshotAs(OutputType.BYTES));
            TestLog.info("Screenshot captured: " + destination.toAbsolutePath());
            return destination;
        } catch (IOException | RuntimeException e) {
            TestLog.error("Screenshot: could not capture for " + testName + ": " + e);
            return null;
        }
    }

    private static String sanitise(String name) {
        return name.replaceAll("[^A-Za-z0-9._-]", "_");
    }
}
