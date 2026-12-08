package com.aggrid.qa.utilities;

import com.aggrid.qa.configuration.Configuration;
import org.openqa.selenium.By;
import org.openqa.selenium.NoSuchElementException;
import org.openqa.selenium.StaleElementReferenceException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedCondition;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.time.Duration;
import java.util.List;
import java.util.function.Function;

/**
 * Every synchronisation point in this suite goes through here.
 *
 * <p>There is no {@code Thread.sleep} anywhere in the project. AG Grid
 * re-renders its row viewport asynchronously after a sort, a filter or a page
 * change, so the only reliable approach is to wait for the observable
 * consequence of the action — a changed attribute, a changed row count, a
 * settled set of cell values — rather than for a fixed amount of time.
 *
 * <p>{@link StaleElementReferenceException} is ignored while polling because
 * AG Grid recycles row and cell elements aggressively; an element found at the
 * start of a poll cycle may legitimately be detached by the end of it.
 */
public final class WaitUtility {

    private final WebDriver driver;
    private final Configuration configuration;

    public WaitUtility(WebDriver driver, Configuration configuration) {
        this.driver = driver;
        this.configuration = configuration;
    }

    private WebDriverWait newWait(Duration timeout) {
        WebDriverWait wait = new WebDriverWait(driver, timeout, configuration.pollInterval());
        wait.ignoring(StaleElementReferenceException.class);
        wait.ignoring(NoSuchElementException.class);
        return wait;
    }

    public <T> T until(ExpectedCondition<T> condition) {
        return newWait(configuration.explicitWait()).until(condition);
    }

    public <T> T until(ExpectedCondition<T> condition, Duration timeout) {
        return newWait(timeout).until(condition);
    }

    public <T> T until(Function<WebDriver, T> condition, String description) {
        try {
            return newWait(configuration.explicitWait()).until(condition);
        } catch (org.openqa.selenium.TimeoutException e) {
            throw new org.openqa.selenium.TimeoutException(
                    "Timed out after " + configuration.explicitWait().toSeconds()
                            + "s waiting for: " + description, e);
        }
    }

    public WebElement visible(By locator) {
        return until(ExpectedConditions.visibilityOfElementLocated(locator));
    }

    public WebElement clickable(By locator) {
        return until(ExpectedConditions.elementToBeClickable(locator));
    }

    public List<WebElement> atLeastOneVisible(By locator) {
        return until(ExpectedConditions.visibilityOfAllElementsLocatedBy(locator));
    }

    public boolean invisible(By locator) {
        return until(ExpectedConditions.invisibilityOfElementLocated(locator));
    }

    /** Waits for an element's attribute to hold an exact value. */
    public void attributeToBe(By locator, String attribute, String expected) {
        until(driver -> {
            WebElement element = driver.findElement(locator);
            return expected.equals(element.getDomAttribute(attribute));
        }, "attribute '" + attribute + "' of " + locator + " to become '" + expected + "'");
    }

    /**
     * Waits until a value stops changing, and returns it.
     *
     * <p>Used when the final value is not known up front — after changing a
     * filter, for example, where the resulting row count is exactly what the
     * test wants to measure.
     *
     * <p><b>Why the reads must be spaced.</b> An earlier version of this method
     * read the value twice in immediate succession and treated two equal reads
     * as settled. That is unsound against a debounced control: AG Grid's text
     * filters wait 500&nbsp;ms after the last keystroke before filtering, so two
     * instant reads both returned the pre-filter value and the method reported
     * "settled" before anything had happened. Comparing across successive poll
     * attempts instead spaces the reads by the configured poll interval, and
     * requiring {@value #DEFAULT_STABLE_READS} equal reads in a row means the
     * value must hold for longer than the debounce window before it is
     * believed.
     */
    public <T> T settled(Function<WebDriver, T> reader, String description) {
        return settled(reader, description, DEFAULT_STABLE_READS);
    }

    /** Number of consecutive equal reads required. At a 250ms poll this spans 750ms. */
    private static final int DEFAULT_STABLE_READS = 3;

    public <T> T settled(Function<WebDriver, T> reader, String description, int requiredStableReads) {
        // Mutable state carried across poll attempts, so the gap between reads
        // is the wait's poll interval rather than nothing at all.
        List<T> lastSeen = new java.util.ArrayList<>(1);
        int[] stableCount = {0};

        return until(driver -> {
            T current;
            try {
                current = reader.apply(driver);
            } catch (StaleElementReferenceException e) {
                return null;
            }
            if (current == null) {
                stableCount[0] = 0;
                lastSeen.clear();
                return null;
            }
            if (!lastSeen.isEmpty() && current.equals(lastSeen.get(0))) {
                stableCount[0]++;
            } else {
                stableCount[0] = 1;
                lastSeen.clear();
                lastSeen.add(current);
            }
            return stableCount[0] >= requiredStableReads ? current : null;
        }, "a settled value for " + description
                + " (" + requiredStableReads + " consecutive equal reads)");
    }
}
