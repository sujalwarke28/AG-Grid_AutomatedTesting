package com.aggrid.qa.pages.components;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.BasePage;
import com.aggrid.qa.pages.GridLocators;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.util.List;

/**
 * Row selection.
 *
 * <p>Selection state is read from the row's {@code aria-selected} attribute and
 * AG Grid's {@code ag-row-selected} class — both of which are what a screen
 * reader and the rendered styling respectively rely on, so verifying them
 * verifies what the user actually perceives.
 */
public final class SelectionComponent extends BasePage {

    public SelectionComponent(WebDriver driver, Configuration configuration) {
        super(driver, configuration);
    }

    public boolean hasSelectionCheckboxes() {
        return isPresent(GridLocators.rowSelectionCheckbox(0));
    }

    public int selectedRowCount() {
        return findAll(GridLocators.SELECTED_ROWS).size();
    }

    public boolean isRowSelected(int rowIndex) {
        WebElement row = wait.visible(GridLocators.rowByIndex(rowIndex));
        boolean ariaSelected = "true".equals(row.getDomAttribute("aria-selected"));
        boolean styled = hasClass(row, "ag-row-selected");
        if (ariaSelected != styled) {
            throw new IllegalStateException("Row " + rowIndex
                    + " reports aria-selected=" + ariaSelected
                    + " but its ag-row-selected class is " + styled
                    + "; the accessible state and the visible state disagree.");
        }
        return ariaSelected;
    }

    /** Clicks a row's checkbox and waits for that row's selection state to flip. */
    public void toggleRow(int rowIndex) {
        boolean before = isRowSelected(rowIndex);
        WebElement checkbox = wait.clickable(GridLocators.rowSelectionCheckbox(rowIndex));
        clickElement(checkbox);
        wait.until(driver -> isRowSelected(rowIndex) != before ? Boolean.TRUE : null,
                "row " + rowIndex + " selection to change from " + before);
    }

    public void selectRow(int rowIndex) {
        if (!isRowSelected(rowIndex)) {
            toggleRow(rowIndex);
        }
    }

    public void deselectRow(int rowIndex) {
        if (isRowSelected(rowIndex)) {
            toggleRow(rowIndex);
        }
    }

    public void selectRows(List<Integer> rowIndexes) {
        for (int rowIndex : rowIndexes) {
            selectRow(rowIndex);
        }
    }

    public boolean hasHeaderSelectAllCheckbox() {
        return isPresent(GridLocators.HEADER_SELECT_ALL_CHECKBOX);
    }

    /** Clicks the header checkbox and waits for the selected count to change. */
    public void toggleSelectAll() {
        int before = selectedRowCount();
        WebElement checkbox = wait.clickable(GridLocators.HEADER_SELECT_ALL_CHECKBOX);
        clickElement(checkbox);
        wait.until(driver -> selectedRowCount() != before ? Boolean.TRUE : null,
                "the selected row count to change from " + before);
    }

    /**
     * The local harness's own selection counter, which reports the true total
     * across the whole dataset rather than only the rendered rows.
     * Absent on the public demo.
     */
    public Integer harnessSelectionCount() {
        List<WebElement> labels = findAll(GridLocators.HARNESS_SELECTION_COUNT);
        if (labels.isEmpty()) {
            return null;
        }
        String raw = labels.get(0).getDomAttribute("data-count");
        if (raw == null) {
            return null;
        }
        try {
            return Integer.valueOf(raw.trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    public void deselectAllViaHarness() {
        List<WebElement> buttons = findAll(GridLocators.HARNESS_DESELECT_ALL);
        if (buttons.isEmpty()) {
            throw new IllegalStateException(
                    "The 'deselect all' control exists only on the local harness target.");
        }
        buttons.get(0).click();
        wait.until(driver -> selectedRowCount() == 0 ? Boolean.TRUE : null,
                "all rows to become deselected");
    }
}
