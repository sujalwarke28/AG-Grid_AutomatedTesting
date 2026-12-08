package com.aggrid.qa.pages.components;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.BasePage;
import com.aggrid.qa.pages.GridLocators;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.util.ArrayList;
import java.util.List;

/**
 * The pagination panel.
 *
 * <h2>Target support</h2>
 * The public AG Grid demo renders this panel but applies AG Grid's own
 * {@code ag-hidden} class to it, and its row summary reads "0 to 0 of 0" — the
 * demo uses virtual scrolling instead of pagination. {@link #isAvailable()}
 * detects that, so pagination tests are skipped on that target rather than
 * failing against a feature that was never switched on.
 */
public final class PaginationComponent extends BasePage {

    public PaginationComponent(WebDriver driver, Configuration configuration) {
        super(driver, configuration);
    }

    /** True only when the panel is genuinely visible and reporting real rows. */
    public boolean isAvailable() {
        if (!isDisplayedAndNotAgHidden(GridLocators.PAGING_PANEL)) {
            return false;
        }
        return totalRowCount() > 0;
    }

    // -------------------------------------------------------------- readings

    public int currentPage() {
        WebElement input = wait.visible(GridLocators.PAGING_CURRENT);
        String value = input.getDomProperty("value");
        return parseCount(value, "current page");
    }

    public int firstRowOnPage() {
        return parseCount(textOf(wait.visible(GridLocators.PAGING_FIRST_ROW)), "first row on page");
    }

    public int lastRowOnPage() {
        return parseCount(textOf(wait.visible(GridLocators.PAGING_LAST_ROW)), "last row on page");
    }

    public int totalRowCount() {
        List<WebElement> elements = findAll(GridLocators.PAGING_ROW_COUNT);
        if (elements.isEmpty()) {
            return 0;
        }
        return parseCount(textOf(elements.get(0)), "total row count");
    }

    public int rowsOnCurrentPage() {
        return lastRowOnPage() - firstRowOnPage() + 1;
    }

    public int pageSize() {
        return parseCount(textOf(wait.visible(GridLocators.PAGE_SIZE_DISPLAY)), "page size");
    }

    public boolean isNextEnabled()     { return !isDisabled(GridLocators.PAGING_NEXT); }
    public boolean isPreviousEnabled() { return !isDisabled(GridLocators.PAGING_PREVIOUS); }
    public boolean isFirstEnabled()    { return !isDisabled(GridLocators.PAGING_FIRST); }
    public boolean isLastEnabled()     { return !isDisabled(GridLocators.PAGING_LAST); }

    private boolean isDisabled(org.openqa.selenium.By locator) {
        WebElement button = wait.visible(locator);
        if (hasClass(button, "ag-disabled")) {
            return true;
        }
        return "true".equals(button.getDomAttribute("aria-disabled"));
    }

    // ------------------------------------------------------------- behaviour

    public void goToNextPage()     { clickPagingButton(GridLocators.PAGING_NEXT, "next"); }
    public void goToPreviousPage() { clickPagingButton(GridLocators.PAGING_PREVIOUS, "previous"); }
    public void goToFirstPage()    { clickPagingButton(GridLocators.PAGING_FIRST, "first"); }

    /**
     * Returns to page 1 if the grid is not already there. Used when resetting
     * state between tests, where "already on page 1" is the normal case and
     * must not be treated as an error.
     */
    public void goToFirstPageIfNeeded() {
        if (isAvailable() && currentPage() != 1) {
            goToFirstPage();
        }
    }
    public void goToLastPage()     { clickPagingButton(GridLocators.PAGING_LAST, "last"); }

    /**
     * Clicks a pagination arrow and waits for the page number to change.
     *
     * <p>The arrows are 16-pixel icon divs inside a flex panel at the bottom of
     * the grid; a DOM click is used because a native click on such a target is
     * prone to landing on the surrounding panel instead. The assertion that
     * follows still observes the real rendered outcome.
     */
    private void clickPagingButton(org.openqa.selenium.By locator, String description) {
        int pageBefore = currentPage();
        WebElement button = wait.visible(locator);
        if (hasClass(button, "ag-disabled")) {
            throw new IllegalStateException(
                    "The '" + description + "' pagination button is disabled on page " + pageBefore + ".");
        }
        clickWithJavascript(button);
        wait.until(driver -> currentPage() != pageBefore ? currentPage() : null,
                "the page number to change from " + pageBefore + " after clicking '" + description + "'");
    }

    /** Available page sizes offered by the page-size selector. */
    public List<Integer> availablePageSizes() {
        openPageSizePicker();
        List<Integer> sizes = new ArrayList<>();
        for (WebElement option : wait.atLeastOneVisible(GridLocators.PAGE_SIZE_OPTIONS)) {
            Integer parsed = tryParse(textOf(option));
            if (parsed != null) {
                sizes.add(parsed);
            }
        }
        closePageSizePicker();
        return sizes;
    }

    /** Selects a page size and waits for the grid to report the new size. */
    public void selectPageSize(int size) {
        openPageSizePicker();
        for (WebElement option : wait.atLeastOneVisible(GridLocators.PAGE_SIZE_OPTIONS)) {
            Integer parsed = tryParse(textOf(option));
            if (parsed != null && parsed == size) {
                clickElement(option);
                wait.until(driver -> pageSize() == size ? Boolean.TRUE : null,
                        "the page size to become " + size);
                return;
            }
        }
        closePageSizePicker();
        throw new IllegalStateException("Page size " + size + " is not offered by the selector.");
    }

    private void openPageSizePicker() {
        WebElement wrapper = wait.visible(GridLocators.PAGE_SIZE_PICKER);
        if (!"true".equals(wrapper.getDomAttribute("aria-expanded"))) {
            // A native click is required here: the picker does not react to a
            // synthetic click() call.
            clickElement(wrapper);
            wait.atLeastOneVisible(GridLocators.PAGE_SIZE_OPTIONS);
        }
    }

    private void closePageSizePicker() {
        WebElement wrapper = wait.visible(GridLocators.PAGE_SIZE_PICKER);
        if ("true".equals(wrapper.getDomAttribute("aria-expanded"))) {
            wrapper.sendKeys(org.openqa.selenium.Keys.ESCAPE);
        }
    }

    // ----------------------------------------------------------------- utils

    private static int parseCount(String raw, String what) {
        Integer parsed = tryParse(raw);
        if (parsed == null) {
            throw new IllegalStateException(
                    "Could not read the " + what + " from the pagination panel; text was '" + raw + "'.");
        }
        return parsed;
    }

    private static Integer tryParse(String raw) {
        if (raw == null) {
            return null;
        }
        String digits = raw.replaceAll("[^0-9]", "");
        if (digits.isEmpty()) {
            return null;
        }
        try {
            return Integer.valueOf(digits);
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
