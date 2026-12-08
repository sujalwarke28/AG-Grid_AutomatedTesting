package com.aggrid.qa.pages;

import org.openqa.selenium.By;

/**
 * Every locator the suite uses, in one place.
 *
 * <p>All of these were verified against the rendered DOM of AG Grid 36.3.0 on
 * 2026-12-08 — both the public demo and the local harness, which run the same
 * library version and therefore the same markup.
 *
 * <p>Locator policy, in priority order:
 * <ol>
 *   <li><b>ARIA and semantic attributes</b> ({@code role}, {@code aria-sort},
 *       {@code aria-selected}, {@code col-id}, {@code row-id}). These are part
 *       of AG Grid's accessibility contract and are the most stable thing the
 *       grid exposes.</li>
 *   <li><b>Documented AG Grid CSS classes</b> ({@code .ag-header-cell},
 *       {@code .ag-paging-button}). Stable across patch releases.</li>
 *   <li><b>{@code data-ref} attributes</b>, used only where AG Grid offers
 *       nothing better — the pagination buttons being the main case.</li>
 * </ol>
 *
 * <p>Generated DOM ids such as {@code ag-41} and {@code ag-5-input} are
 * deliberately never used: AG Grid allocates them by construction order, so
 * they change whenever the grid configuration changes.
 */
public final class GridLocators {

    private GridLocators() {
    }

    // ------------------------------------------------------------ containers

    public static final By GRID_ROOT        = By.cssSelector("div.ag-root-wrapper");
    public static final By GRID_BODY        = By.cssSelector("div.ag-body");
    public static final By ROW_CONTAINER    = By.cssSelector("div.ag-grid-scrolling-container");
    public static final By VERTICAL_VIEWPORT= By.cssSelector("div.ag-body-vertical-scroll-viewport");
    public static final By LOADING_OVERLAY  = By.cssSelector("div.ag-overlay-loading-center");

    // --------------------------------------------------------------- headers

    public static final By HEADER_ROW       = By.cssSelector("div.ag-header-row");
    /**
     * Column headers only.
     *
     * <p>The floating-filter row is built from {@code .ag-header-cell[col-id]}
     * elements too, so an unqualified query returns every column twice: once as
     * its header and once as its filter cell, which is not sortable and carries
     * no title.
     */
    public static final By HEADER_CELLS     =
            By.cssSelector("div.ag-header-cell[col-id]:not(.ag-floating-filter)");

    public static By headerCell(String columnId) {
        return By.cssSelector(
                "div.ag-header-cell[col-id='" + columnId + "']:not(.ag-floating-filter)");
    }

    public static By headerLabel(String columnId) {
        return By.cssSelector(
                "div.ag-header-cell[col-id='" + columnId + "'] span.ag-header-cell-text");
    }

    /** The clickable region of a header; clicking the cell itself can hit the resize handle. */
    public static By headerClickTarget(String columnId) {
        return By.cssSelector(
                "div.ag-header-cell[col-id='" + columnId + "'] div.ag-header-cell-label");
    }

    public static By headerMenuButton(String columnId) {
        return By.cssSelector(
                "div.ag-header-cell[col-id='" + columnId + "'] span.ag-header-cell-menu-button");
    }

    public static By headerResizeHandle(String columnId) {
        return By.cssSelector(
                "div.ag-header-cell[col-id='" + columnId + "'] div.ag-header-cell-resize");
    }

    // ------------------------------------------------------------ rows/cells

    /** Rendered rows only. AG Grid virtualises, so this is the viewport, not the dataset. */
    public static final By RENDERED_ROWS = By.cssSelector("div.ag-row[row-index]");

    public static By rowByIndex(int rowIndex) {
        return By.cssSelector("div.ag-row[row-index='" + rowIndex + "']");
    }

    public static By rowById(String rowId) {
        return By.cssSelector("div.ag-row[row-id='" + rowId + "']");
    }

    public static By cellsInColumn(String columnId) {
        return By.cssSelector("div.ag-row[row-index] div.ag-cell[col-id='" + columnId + "']");
    }

    public static By cell(int rowIndex, String columnId) {
        return By.cssSelector("div.ag-row[row-index='" + rowIndex + "'] "
                + "div.ag-cell[col-id='" + columnId + "']");
    }

    public static final By SELECTED_ROWS = By.cssSelector("div.ag-row.ag-row-selected");

    /**
     * The <em>wrapper</em> of a row's selection checkbox, not the input.
     *
     * <p>AG Grid renders the real {@code <input type=checkbox>} transparent and
     * paints the visible 16x16 box on the surrounding
     * {@code .ag-checkbox-input-wrapper}. Selenium therefore reports the input
     * as not displayed, and waiting for its visibility times out. The wrapper
     * is what the user sees and clicks, so it is what the suite targets; the
     * wrapper also carries the {@code ag-checked} class.
     */
    public static By rowSelectionCheckbox(int rowIndex) {
        return By.cssSelector("div.ag-row[row-index='" + rowIndex + "'] "
                + "div.ag-selection-checkbox div.ag-checkbox-input-wrapper");
    }

    public static final By HEADER_SELECT_ALL_CHECKBOX = By.cssSelector(
            "div.ag-header-cell[col-id='ag-Grid-SelectionColumn'] div.ag-checkbox-input-wrapper");

    // ------------------------------------------------------------ pagination

    public static final By PAGING_PANEL      = By.cssSelector("div.ag-paging-panel");
    public static final By PAGING_FIRST      = By.cssSelector("div.ag-paging-button[data-ref='btFirst']");
    public static final By PAGING_PREVIOUS   = By.cssSelector("div.ag-paging-button[data-ref='btPrevious']");
    public static final By PAGING_NEXT       = By.cssSelector("div.ag-paging-button[data-ref='btNext']");
    public static final By PAGING_LAST       = By.cssSelector("div.ag-paging-button[data-ref='btLast']");
    public static final By PAGING_CURRENT    = By.cssSelector("div.ag-paging-number[data-ref='lbCurrentInput'] input");
    public static final By PAGING_TOTAL      = By.cssSelector("span[data-ref='lbTotal'], span.ag-paging-number[data-ref='lbTotal']");
    public static final By PAGING_FIRST_ROW  = By.cssSelector("span[data-ref='lbFirstRowOnPage']");
    public static final By PAGING_LAST_ROW   = By.cssSelector("span[data-ref='lbLastRowOnPage']");
    public static final By PAGING_ROW_COUNT  = By.cssSelector("span[data-ref='lbRecordCount']");
    public static final By PAGE_SIZE_PICKER  = By.cssSelector("span.ag-paging-page-size div.ag-picker-field-wrapper");
    public static final By PAGE_SIZE_DISPLAY = By.cssSelector("span.ag-paging-page-size div.ag-picker-field-display");
    public static final By PAGE_SIZE_OPTIONS = By.cssSelector("div.ag-select-list div.ag-list-item");

    // --------------------------------------------------------------- filters

    /** Quick filter. The local harness adds a data-test hook; the live demo uses AG Grid's own toolbar input. */
    public static final By QUICK_FILTER = By.cssSelector(
            "input[data-test='quick-filter'], input.ag-toolbar-input-field");

    /**
     * The text input inside a column's floating filter.
     *
     * <p>Note that {@code .ag-floating-filter-input} is a wrapper {@code div},
     * not the input itself — the input carries
     * {@code .ag-input-field-input}. The floating filter row is
     * {@code .ag-header-row-filter}, and each cell is
     * {@code .ag-header-cell.ag-floating-filter}.
     */
    public static By floatingFilterInput(String columnId) {
        // A number column's floating filter holds two inputs: the visible
        // numeric one, and a disabled text input carrying 'ag-hidden' that AG
        // Grid swaps in for range filters. Excluding the hidden wrapper picks
        // the right one.
        return By.cssSelector("div.ag-header-row-filter "
                + "div.ag-header-cell.ag-floating-filter[col-id='" + columnId + "'] "
                + "div.ag-floating-filter-input > div:not(.ag-hidden) input.ag-input-field-input");
    }

    public static By floatingFilterButton(String columnId) {
        return By.cssSelector("div.ag-header-row-filter "
                + "div.ag-header-cell.ag-floating-filter[col-id='" + columnId + "'] "
                + "button.ag-floating-filter-button-button");
    }

    public static By filterActiveIndicator(String columnId) {
        return By.cssSelector("div.ag-header-cell[col-id='" + columnId + "'] .ag-filter-active");
    }

    // ---- The filter popup, used for range filtering on a numeric column ----
    //
    // Structure confirmed by probing AG Grid 36.3.0:
    //   div.ag-filter > form.ag-filter-wrapper      ('ag-filter-wrapper' is a FORM, not a div)
    //     div.ag-filter-select  > div.ag-picker-field-wrapper   (the operator picker)
    //     div.ag-filter-body
    //       div.ag-filter-from.ag-filter-filter > input          (the lower bound)
    //       div.ag-filter-to.ag-filter-filter   > input          (the upper bound,
    //                                                             'ag-hidden' unless
    //                                                             the operator is a range)
    public static final By FILTER_POPUP      = By.cssSelector("div.ag-filter");
    public static final By FILTER_TYPE_PICKER = By.cssSelector(
            "div.ag-filter div.ag-filter-select div.ag-picker-field-wrapper");
    public static final By FILTER_FROM_INPUT = By.cssSelector(
            "div.ag-filter div.ag-filter-from input.ag-input-field-input");
    public static final By FILTER_TO_INPUT   = By.cssSelector(
            "div.ag-filter div.ag-filter-to input.ag-input-field-input");
    public static final By SELECT_LIST_ITEMS = By.cssSelector("div.ag-select-list div.ag-list-item");

    // ----------------------------------------------------------- harness only

    /** Convenience controls that exist only on the local harness page. */
    public static final By HARNESS_CLEAR_FILTERS = By.cssSelector("[data-test='clear-filters']");
    public static final By HARNESS_CLEAR_SORT    = By.cssSelector("[data-test='clear-sort']");
    public static final By HARNESS_SELECT_ALL    = By.cssSelector("[data-test='select-all']");
    public static final By HARNESS_DESELECT_ALL  = By.cssSelector("[data-test='deselect-all']");
    public static final By HARNESS_SELECTION_COUNT = By.cssSelector("[data-test='selection-count']");
}
