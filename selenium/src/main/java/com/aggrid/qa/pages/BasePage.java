package com.aggrid.qa.pages;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.utilities.WaitUtility;
import org.openqa.selenium.By;
import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.util.List;

/**
 * Shared behaviour for every page object: the driver handle, the configuration
 * and the wait helper, plus the few low-level interactions page objects need.
 *
 * <p>Page objects expose <em>what a user can do</em> and <em>what a user can
 * see</em>. They never assert — assertions belong to the tests, so that a
 * failure message describes the business expectation that broke rather than a
 * mechanical step inside a helper.
 */
public abstract class BasePage {

    protected final WebDriver driver;
    protected final Configuration configuration;
    protected final WaitUtility wait;

    protected BasePage(WebDriver driver, Configuration configuration) {
        this.driver = driver;
        this.configuration = configuration;
        this.wait = new WaitUtility(driver, configuration);
    }

    protected JavascriptExecutor js() {
        return (JavascriptExecutor) driver;
    }

    protected List<WebElement> findAll(By locator) {
        return driver.findElements(locator);
    }

    protected boolean isPresent(By locator) {
        return !driver.findElements(locator).isEmpty();
    }

    /**
     * True when the element exists and is not hidden by AG Grid's own
     * {@code ag-hidden} class. The public demo renders a pagination panel it
     * has disabled, so presence alone is not evidence that a feature is live.
     */
    protected boolean isDisplayedAndNotAgHidden(By locator) {
        List<WebElement> elements = driver.findElements(locator);
        if (elements.isEmpty()) {
            return false;
        }
        WebElement element = elements.get(0);
        String classes = element.getDomAttribute("class");
        boolean agHidden = classes != null && classes.contains("ag-hidden");
        return element.isDisplayed() && !agHidden;
    }

    protected boolean hasClass(WebElement element, String cssClass) {
        String classes = element.getDomAttribute("class");
        return classes != null && List.of(classes.trim().split("\\s+")).contains(cssClass);
    }

    /**
     * Scrolls an element into view and clicks it with the real mouse.
     *
     * <p>This is the default way the suite clicks anything. A native click
     * dispatches the full pointer event sequence, which matters more than it
     * might appear: AG Grid's page-size and filter-type pickers open on the
     * pointer sequence and ignore a bare synthetic {@code click()}, so a
     * JavaScript click on them silently does nothing at all.
     */
    protected void clickElement(WebElement element) {
        scrollIntoView(element);
        element.click();
    }

    /**
     * Clicks an element without scrolling to it first.
     *
     * <p>For elements inside an open AG Grid popup. Calling
     * {@code scrollIntoView} on a popup's own contents scrolls the page
     * underneath it, and AG Grid repositions or tears down a popup whose
     * anchor has moved — after which the next keystroke lands on a detached
     * element and fails as "element not interactable".
     */
    protected void clickInPlace(WebElement element) {
        element.click();
    }

    /**
     * Clicks via the DOM rather than the mouse.
     *
     * <p>Reserved for AG Grid's pagination arrows: 16-pixel icon divs in a
     * sticky footer panel, where a native click is liable to land on the
     * surrounding panel instead. Everything else uses {@link #clickElement}
     * and real key presses, because a test that bypasses the browser's event
     * path stops testing the user interface.
     */
    protected void clickWithJavascript(WebElement element) {
        js().executeScript("arguments[0].click();", element);
    }

    protected void scrollIntoView(WebElement element) {
        js().executeScript(
                "arguments[0].scrollIntoView({block:'center', inline:'center'});", element);
    }

    /** Text of an element with surrounding whitespace and non-breaking spaces removed. */
    protected String textOf(WebElement element) {
        String text = element.getText();
        return text == null ? "" : text.replace(' ', ' ').trim();
    }
}
