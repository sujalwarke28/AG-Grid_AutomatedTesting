package com.aggrid.qa.pages.components;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.BasePage;
import com.aggrid.qa.pages.GridLocators;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.interactions.Actions;

import java.util.ArrayList;
import java.util.List;

/**
 * The grid's header row: column titles, sorting and column sizing.
 */
public final class GridHeaderComponent extends BasePage {

    public GridHeaderComponent(WebDriver driver, Configuration configuration) {
        super(driver, configuration);
    }

    /** Column ids currently rendered, excluding AG Grid's own utility columns. */
    public List<String> dataColumnIds() {
        List<String> ids = new ArrayList<>();
        for (WebElement header : wait.atLeastOneVisible(GridLocators.HEADER_CELLS)) {
            String columnId = header.getDomAttribute("col-id");
            if (columnId != null && !columnId.startsWith("ag-Grid-")) {
                ids.add(columnId);
            }
        }
        return ids;
    }

    public List<String> headerTitles() {
        List<String> titles = new ArrayList<>();
        for (String columnId : dataColumnIds()) {
            titles.add(headerTitle(columnId));
        }
        return titles;
    }

    public String headerTitle(String columnId) {
        return textOf(wait.visible(GridLocators.headerLabel(columnId)));
    }

    public boolean hasColumn(String columnId) {
        return isPresent(GridLocators.headerCell(columnId));
    }

    public boolean isSortable(String columnId) {
        WebElement header = wait.visible(GridLocators.headerCell(columnId));
        return hasClass(header, "ag-header-cell-sortable");
    }

    public SortState sortState(String columnId) {
        WebElement header = wait.visible(GridLocators.headerCell(columnId));
        return SortState.fromAria(header.getDomAttribute("aria-sort"));
    }

    /**
     * Clicks a column header once and waits for AG Grid to publish the new
     * sort state through {@code aria-sort}.
     *
     * <p>AG Grid cycles ascending, then descending, then back to unsorted. The
     * wait is on the attribute actually changing, so no fixed delay is needed.
     */
    public SortState clickHeader(String columnId) {
        SortState before = sortState(columnId);
        WebElement target = wait.clickable(GridLocators.headerClickTarget(columnId));
        scrollIntoView(target);
        target.click();

        return wait.until(driver -> {
            SortState now = sortState(columnId);
            return now == before ? null : now;
        }, "sort state of column '" + columnId + "' to change from " + before);
    }

    /** Clicks until the column reaches the requested state, or fails loudly. */
    public void sortBy(String columnId, SortState desired) {
        if (!isSortable(columnId)) {
            throw new IllegalStateException(
                    "Column '" + columnId + "' is not sortable on target '"
                            + configuration.targetName() + "'.");
        }
        // Three clicks is the full ascending -> descending -> none cycle, so any
        // reachable state is at most three clicks away from any other.
        for (int attempt = 0; attempt < 3; attempt++) {
            if (sortState(columnId) == desired) {
                return;
            }
            clickHeader(columnId);
        }
        if (sortState(columnId) != desired) {
            throw new IllegalStateException("Could not put column '" + columnId
                    + "' into state " + desired + "; it is in " + sortState(columnId) + ".");
        }
    }

    public int columnWidth(String columnId) {
        WebElement header = wait.visible(GridLocators.headerCell(columnId));
        return header.getRect().getWidth();
    }

    /**
     * Drags a column's resize handle horizontally.
     *
     * <p>Uses {@link Actions} rather than a synthetic event, because column
     * resizing is a genuine pointer-drag interaction and firing a mousemove
     * directly would not exercise AG Grid's drag tracking.
     */
    public void resizeColumn(String columnId, int offsetPixels) {
        WebElement handle = wait.visible(GridLocators.headerResizeHandle(columnId));
        new Actions(driver)
                .moveToElement(handle)
                .clickAndHold()
                .moveByOffset(offsetPixels, 0)
                .release()
                .perform();
    }

    public boolean hasActiveFilterIndicator(String columnId) {
        return isPresent(GridLocators.filterActiveIndicator(columnId));
    }
}
