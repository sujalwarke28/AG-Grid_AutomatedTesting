package com.aggrid.qa.pages.components;

import com.aggrid.qa.utilities.TestLog;
import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.BasePage;
import com.aggrid.qa.pages.GridLocators;
import org.openqa.selenium.Keys;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.interactions.Actions;

import java.util.List;

/**
 * Filtering: the quick filter that searches every column, and the per-column
 * floating filters.
 *
 * <p>Text is typed key by key with {@code sendKeys} rather than injected, so
 * the grid's own debounced input handling is exercised the way a user would
 * trigger it. Each method then waits for the grid's row count to settle, which
 * is the observable signal that filtering has finished.
 */
public final class FilterComponent extends BasePage {

    private final GridBodyComponent body;

    public FilterComponent(WebDriver driver, Configuration configuration, GridBodyComponent body) {
        super(driver, configuration);
        this.body = body;
    }

    public boolean hasQuickFilter() {
        return isDisplayedAndNotAgHidden(GridLocators.QUICK_FILTER);
    }

    public boolean hasFloatingFilter(String columnId) {
        return isPresent(GridLocators.floatingFilterInput(columnId));
    }

    /**
     * Types into the quick filter and waits until the rendered rows stop
     * changing, then returns the number of rows the grid reports.
     */
    public int applyQuickFilter(String text) {
        WebElement input = wait.visible(GridLocators.QUICK_FILTER);
        scrollIntoView(input);
        clearField(input);
        input.sendKeys(text);
        return waitForRowCountToSettle();
    }

    public int clearQuickFilter() {
        WebElement input = wait.visible(GridLocators.QUICK_FILTER);
        clearField(input);
        return waitForRowCountToSettle();
    }

    /**
     * Types into a column's floating filter input.
     *
     * <p>Waits first for AG Grid to mark the column as filtered, which is the
     * grid's own confirmation that it accepted the input and that its debounce
     * has elapsed, and only then for the row count to settle. Waiting on the
     * count alone would be ambiguous while the debounce is still pending.
     */
    public int applyColumnFilter(String columnId, String text) {
        WebElement input = wait.visible(GridLocators.floatingFilterInput(columnId));
        scrollIntoView(input);
        clearField(input);
        input.sendKeys(text);
        waitForFilterToBecomeActive(columnId);
        return waitForRowCountToSettle();
    }

    private void waitForFilterToBecomeActive(String columnId) {
        wait.until(driver -> driver.findElements(
                        GridLocators.filterActiveIndicator(columnId)).isEmpty() ? null : Boolean.TRUE,
                "AG Grid to mark column '" + columnId + "' as filtered");
    }

    public int clearColumnFilter(String columnId) {
        WebElement input = wait.visible(GridLocators.floatingFilterInput(columnId));
        clearField(input);
        return waitForRowCountToSettle();
    }

    /**
     * Applies a bounded numeric filter through a column's filter popup, using
     * AG Grid's "Between" operator.
     *
     * <p>"Between" is how AG Grid 36's number filter expresses two bounds in a
     * single operator: choosing it reveals a second value input, which
     * otherwise carries {@code ag-hidden}. (Earlier AG Grid releases labelled
     * the same operator "In range"; the label is read from the picker, so a
     * wrong guess fails with the list of operators the grid actually offers
     * rather than with a bare timeout.) The grid's separate AND/OR
     * multi-condition UI is a different mechanism and is not used here;
     * combining conditions across two columns is covered by its own test.
     *
     * @return the row count the grid reports once filtering settles
     */
    public int applyNumericRangeFilter(String columnId, int from, int to) {
        openFilterPopup(columnId);

        chooseFilterType(wait.visible(GridLocators.FILTER_TYPE_PICKER), "Between");

        WebElement lower = wait.visible(GridLocators.FILTER_FROM_INPUT);
        clearField(lower);
        lower.sendKeys(String.valueOf(from));

        // The upper-bound input only becomes visible once the range operator is
        // selected, so it is waited for rather than assumed present.
        WebElement upper = wait.visible(GridLocators.FILTER_TO_INPUT);
        clearField(upper);
        upper.sendKeys(String.valueOf(to));

        closeFilterPopup();
        waitForFilterToBecomeActive(columnId);
        return waitForRowCountToSettle();
    }

    private void openFilterPopup(String columnId) {
        WebElement button = wait.clickable(GridLocators.floatingFilterButton(columnId));
        clickElement(button);
        wait.visible(GridLocators.FILTER_POPUP);
    }

    /**
     * Dismisses the filter popup with the Escape key.
     *
     * <p>The key is sent through {@link Actions}, which delivers it to whatever
     * currently has focus. Sending it to the popup element instead fails:
     * {@code div.ag-filter} is a plain container and WebDriver rejects
     * keystrokes aimed at a non-focusable element as "element not
     * interactable".
     */
    private void closeFilterPopup() {
        new Actions(driver).sendKeys(Keys.ESCAPE).perform();
        wait.until(driver -> {
            List<WebElement> popups = driver.findElements(GridLocators.FILTER_POPUP);
            return popups.isEmpty() || !popups.get(0).isDisplayed() ? Boolean.TRUE : null;
        }, "the filter popup to close");
    }

    /**
     * Opens one of the filter's type pickers and chooses an option by its label.
     * Native clicks only: these pickers ignore synthetic click events.
     */
    private void chooseFilterType(WebElement picker, String optionLabel) {
        clickInPlace(picker);
        List<WebElement> options = wait.atLeastOneVisible(GridLocators.SELECT_LIST_ITEMS);
        List<String> offered = new java.util.ArrayList<>();
        for (WebElement option : options) {
            String label = textOf(option);
            offered.add(label);
            if (label.equalsIgnoreCase(optionLabel)) {
                clickInPlace(option);
                return;
            }
        }
        throw new IllegalStateException("Filter type '" + optionLabel
                + "' was not offered. The picker offers: " + offered);
    }

    /**
     * Clears an input with ordinary key presses.
     *
     * <p>Deliberately avoids a select-all modifier chord. An earlier version
     * sent {@code COMMAND+A} followed by {@code DELETE}, which worked on a
     * plain page input but broke inside AG Grid's filter popup: the popup's own
     * keyboard handling reacted to the chord, the input was detached, and the
     * following keystroke failed with "element not interactable". Pressing
     * {@code END} and then backspacing over the existing characters is what a
     * user would do and touches nothing else.
     */
    private void clearField(WebElement field) {
        field.click();
        String current = field.getDomProperty("value");
        int length = current == null ? 0 : current.length();

        field.sendKeys(Keys.END);
        for (int i = 0; i < length; i++) {
            field.sendKeys(Keys.BACK_SPACE);
        }

        String remaining = field.getDomProperty("value");
        if (remaining != null && !remaining.isEmpty()) {
            // Last resort, and reported rather than hidden, so a field that
            // resists clearing does not quietly corrupt the next assertion.
            TestLog.warn("Filter: backspacing left '" + remaining
                    + "' in the field; falling back to WebElement.clear()");
            field.clear();
        }
    }

    /**
     * Waits for the grid's reported row count to stop changing, then returns it.
     * This is the synchronisation point after any filter change.
     */
    private int waitForRowCountToSettle() {
        Integer settled = wait.settled(driver -> {
            try {
                return body.reportedDataRowCount();
            } catch (RuntimeException e) {
                return null;
            }
        }, "the filtered row count");
        return settled == null ? 0 : settled;
    }
}
