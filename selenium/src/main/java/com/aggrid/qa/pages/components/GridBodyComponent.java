package com.aggrid.qa.pages.components;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.BasePage;
import com.aggrid.qa.pages.GridLocators;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The grid's row area.
 *
 * <h2>Virtual scrolling</h2>
 * AG Grid keeps only the visible rows in the DOM. Inspection of the public
 * demo found 17 row elements present for a 1000-row dataset. Two consequences
 * shape this class:
 * <ul>
 *   <li>{@link #renderedRowCount()} is the size of the <em>viewport</em>, and
 *       is never used as the dataset size. The dataset size comes from
 *       {@code aria-rowcount} or the pagination summary instead.</li>
 *   <li>{@link #collectColumnValues(String, int)} scrolls the viewport and
 *       accumulates values keyed by {@code row-index}, so a value is counted
 *       once even though rows are re-rendered repeatedly during the scroll.</li>
 * </ul>
 */
public final class GridBodyComponent extends BasePage {

    public GridBodyComponent(WebDriver driver, Configuration configuration) {
        super(driver, configuration);
    }

    // ------------------------------------------------------------ row counts

    /** Rows currently in the DOM. This is the rendered viewport, not the dataset. */
    public int renderedRowCount() {
        return findAll(GridLocators.RENDERED_ROWS).size();
    }

    /**
     * Total rows the grid reports through {@code aria-rowcount}, minus the
     * header rows that value includes.
     *
     * <p>AG Grid counts every rendered header row in {@code aria-rowcount}, so
     * the offset is derived from the actual number of header rows rather than
     * assumed to be one — a floating-filter row makes it two.
     */
    public int reportedDataRowCount() {
        WebElement root = wait.visible(GridLocators.GRID_ROOT);
        WebElement grid = root.findElement(org.openqa.selenium.By.cssSelector("[aria-rowcount]"));
        String raw = grid.getDomAttribute("aria-rowcount");
        if (raw == null) {
            throw new IllegalStateException("The grid did not expose aria-rowcount.");
        }
        int headerRows = findAll(GridLocators.HEADER_ROW).size();
        return Integer.parseInt(raw.trim()) - Math.max(headerRows, 1);
    }

    public void waitForRowsToRender() {
        wait.until(driver -> renderedRowCount() > 0 ? renderedRowCount() : null,
                "at least one grid row to render");
    }

    // ---------------------------------------------------------- cell reading

    /** Displayed text of one cell, located by row index and column id. */
    public String cellText(int rowIndex, String columnId) {
        WebElement cell = wait.visible(GridLocators.cell(rowIndex, columnId));
        return textOf(cell);
    }

    /**
     * Column values for the rows currently rendered, in display order.
     *
     * <p>This is what "verify the actual displayed data order" means for a
     * virtualised grid: the order the user can actually see.
     */
    public List<String> visibleColumnValues(String columnId) {
        return wait.settled(driver -> {
            Map<Integer, String> byRowIndex = new LinkedHashMap<>();
            for (WebElement row : driver.findElements(GridLocators.RENDERED_ROWS)) {
                String indexAttribute = row.getDomAttribute("row-index");
                if (indexAttribute == null) {
                    continue;
                }
                List<WebElement> cells = row.findElements(
                        org.openqa.selenium.By.cssSelector("div.ag-cell[col-id='" + columnId + "']"));
                if (cells.isEmpty()) {
                    continue;
                }
                byRowIndex.put(Integer.parseInt(indexAttribute), textOf(cells.get(0)));
            }
            if (byRowIndex.isEmpty()) {
                return null;
            }
            return byRowIndex.entrySet().stream()
                    .sorted(Map.Entry.comparingByKey())
                    .map(Map.Entry::getValue)
                    .toList();
        }, "visible values of column '" + columnId + "'");
    }

    /**
     * Scrolls the row viewport from the top and collects up to {@code maxRows}
     * values of a column, in row order.
     *
     * <p>Used where a check needs more rows than fit on screen — verifying that
     * a sort holds beyond the first screenful, for instance. Deliberately
     * bounded: scrolling all 1000 rows of the demo would make a single
     * assertion slower than the rest of the suite combined, for no extra
     * diagnostic value.
     */
    public List<String> collectColumnValues(String columnId, int maxRows) {
        Map<Integer, String> collected = new LinkedHashMap<>();
        WebElement viewport = wait.visible(GridLocators.VERTICAL_VIEWPORT);

        scrollViewportTo(viewport, 0);
        harvestInto(collected, columnId);

        int rowHeight = measuredRowHeight();
        int rowsPerScreen = Math.max(1, renderedRowCount() - 2);
        int step = rowHeight * rowsPerScreen;

        int previousSize = -1;
        int scrollTop = 0;
        // Bounded so a grid that stops scrolling cannot spin forever.
        int maxIterations = (maxRows / Math.max(rowsPerScreen, 1)) + 5;

        for (int iteration = 0; iteration < maxIterations && collected.size() < maxRows; iteration++) {
            scrollTop += step;
            scrollViewportTo(viewport, scrollTop);
            harvestInto(collected, columnId);
            if (collected.size() == previousSize) {
                break; // reached the bottom; nothing new appeared
            }
            previousSize = collected.size();
        }

        return collected.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(Map.Entry::getValue)
                .limit(maxRows)
                .toList();
    }

    private void harvestInto(Map<Integer, String> target, String columnId) {
        // Wait for the viewport to settle after the scroll before reading, so a
        // half-rendered frame is never recorded.
        List<String> ignored = visibleColumnValues(columnId);
        for (WebElement row : findAll(GridLocators.RENDERED_ROWS)) {
            try {
                String indexAttribute = row.getDomAttribute("row-index");
                if (indexAttribute == null) {
                    continue;
                }
                List<WebElement> cells = row.findElements(
                        org.openqa.selenium.By.cssSelector("div.ag-cell[col-id='" + columnId + "']"));
                if (!cells.isEmpty()) {
                    target.put(Integer.parseInt(indexAttribute), textOf(cells.get(0)));
                }
            } catch (org.openqa.selenium.StaleElementReferenceException e) {
                // A recycled row; the next scroll iteration will pick it up again.
            }
        }
        if (ignored.isEmpty()) {
            throw new IllegalStateException("No rows were readable while scrolling column " + columnId);
        }
    }

    private void scrollViewportTo(WebElement viewport, int scrollTop) {
        js().executeScript("arguments[0].scrollTop = arguments[1];", viewport, scrollTop);
        wait.settled(driver -> js().executeScript(
                "return arguments[0].scrollTop;", viewport), "the viewport scroll position");
    }

    private int measuredRowHeight() {
        List<WebElement> rows = findAll(GridLocators.RENDERED_ROWS);
        if (rows.isEmpty()) {
            throw new IllegalStateException("Cannot measure row height: no rows rendered.");
        }
        int height = rows.get(0).getRect().getHeight();
        return height > 0 ? height : 42;
    }

    public void scrollToTop() {
        scrollViewportTo(wait.visible(GridLocators.VERTICAL_VIEWPORT), 0);
    }

    /** Row ids of the rows currently rendered. */
    public List<String> visibleRowIds() {
        List<String> ids = new ArrayList<>();
        for (WebElement row : findAll(GridLocators.RENDERED_ROWS)) {
            String rowId = row.getDomAttribute("row-id");
            if (rowId != null) {
                ids.add(rowId);
            }
        }
        return ids;
    }
}
