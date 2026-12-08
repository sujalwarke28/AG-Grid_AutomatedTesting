package com.aggrid.qa.pages;

import com.aggrid.qa.configuration.Configuration;
import com.aggrid.qa.pages.components.FilterComponent;
import com.aggrid.qa.pages.components.GridBodyComponent;
import com.aggrid.qa.pages.components.GridHeaderComponent;
import com.aggrid.qa.pages.components.PaginationComponent;
import com.aggrid.qa.pages.components.SelectionComponent;
import org.openqa.selenium.WebDriver;

/**
 * The page under test, composed of the grid's five functional areas.
 *
 * <p>A single page object for a grid this large would be unreadable, so each
 * area is its own component and a test reads as the behaviour it describes:
 * {@code grid.header().sortBy("name", ASCENDING)} then
 * {@code grid.body().visibleColumnValues("name")}.
 *
 * <p>The same page object drives both targets. The public demo and the local
 * harness run AG Grid 36.3.0, so they emit the same markup; only which
 * features are switched on differs, and that is handled by configuration
 * rather than by a second set of page objects.
 */
public final class AgGridPage extends BasePage {

    private final GridHeaderComponent header;
    private final GridBodyComponent body;
    private final PaginationComponent pagination;
    private final FilterComponent filters;
    private final SelectionComponent selection;

    public AgGridPage(WebDriver driver, Configuration configuration) {
        super(driver, configuration);
        this.header = new GridHeaderComponent(driver, configuration);
        this.body = new GridBodyComponent(driver, configuration);
        this.pagination = new PaginationComponent(driver, configuration);
        this.selection = new SelectionComponent(driver, configuration);
        this.filters = new FilterComponent(driver, configuration, body);
    }

    /**
     * Navigates to the configured target and waits until the grid is usable:
     * the wrapper exists, any loading overlay has gone, header cells are
     * rendered and at least one data row is present.
     */
    public AgGridPage open() {
        driver.get(configuration.applicationUrl());
        return waitUntilReady();
    }

    public AgGridPage waitUntilReady() {
        wait.visible(GridLocators.GRID_ROOT);
        if (isPresent(GridLocators.LOADING_OVERLAY)) {
            wait.invisible(GridLocators.LOADING_OVERLAY);
        }
        wait.atLeastOneVisible(GridLocators.HEADER_CELLS);
        body.waitForRowsToRender();
        return this;
    }

    public GridHeaderComponent header()      { return header; }
    public GridBodyComponent body()          { return body; }
    public PaginationComponent pagination()  { return pagination; }
    public FilterComponent filters()         { return filters; }
    public SelectionComponent selection()    { return selection; }

    public String title() {
        return driver.getTitle();
    }

    public String currentUrl() {
        return driver.getCurrentUrl();
    }

    /**
     * Returns the grid to a clean state between tests without reloading the
     * page, where the target offers the controls to do so. Falls back to a
     * reload, which always works but costs a page load.
     */
    public void resetToDefaultState() {
        boolean resetLocally = false;
        if (isPresent(GridLocators.HARNESS_CLEAR_FILTERS)
                && isPresent(GridLocators.HARNESS_CLEAR_SORT)) {
            findAll(GridLocators.HARNESS_CLEAR_FILTERS).get(0).click();
            findAll(GridLocators.HARNESS_CLEAR_SORT).get(0).click();
            findAll(GridLocators.HARNESS_DESELECT_ALL).get(0).click();
            resetLocally = true;
        }
        if (!resetLocally) {
            driver.navigate().refresh();
            waitUntilReady();
        }
        // Paging position is not cleared by the harness buttons, and a test that
        // left the grid on page 7 must not hand page 7 to the next test.
        pagination.goToFirstPageIfNeeded();
        body.scrollToTop();
    }
}
