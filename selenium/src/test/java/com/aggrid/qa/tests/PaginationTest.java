package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;
import static org.testng.Assert.assertTrue;

/**
 * Pagination.
 *
 * <p><b>Target support.</b> DOM inspection on 2026-12-08 found that AG Grid's
 * public demo renders its pagination panel with the {@code ag-hidden} class and
 * a row summary of "0 to 0 of 0": the demo presents 1000 rows through virtual
 * scrolling rather than pages. Every test here is therefore gated on the
 * target's {@code feature.pagination} flag and reports as SKIPPED on the
 * remote target, with the reason recorded. They are verified against the local
 * harness, where pagination is switched on.
 */
public class PaginationTest extends BaseTest {

    @Test(description = "The pagination panel reports the size of the whole dataset")
    public void paginationPanelReportsTheFullDataset() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int total = grid.pagination().totalRowCount();
        assertTrue(total >= configuration.minimumRowCount(),
                "The pagination panel reports " + total + " rows but the dataset should hold at "
                        + "least " + configuration.minimumRowCount());

        assertEquals(grid.pagination().currentPage(), 1,
                "A freshly reset grid should be on page 1");
        assertEquals(grid.pagination().firstRowOnPage(), 1,
                "Page 1 should start at row 1");
    }

    @Test(description = "The first page fills to the configured page size")
    public void firstPageHoldsOneFullPageOfRows() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int pageSize = grid.pagination().pageSize();
        int rowsOnPage = grid.pagination().rowsOnCurrentPage();

        assertEquals(rowsOnPage, pageSize,
                "With " + grid.pagination().totalRowCount() + " rows in the dataset, page 1 "
                        + "should hold a full page of " + pageSize + " rows but holds " + rowsOnPage);
    }

    @Test(description = "Next-page navigation advances the page number and the row window")
    public void nextPageAdvancesThePageAndTheRowWindow() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int pageBefore = grid.pagination().currentPage();
        int firstRowBefore = grid.pagination().firstRowOnPage();
        int lastRowBefore = grid.pagination().lastRowOnPage();
        List<String> rowIdsBefore = grid.body().visibleRowIds();

        assertTrue(grid.pagination().isNextEnabled(),
                "The next-page button should be enabled on page " + pageBefore);
        grid.pagination().goToNextPage();

        assertEquals(grid.pagination().currentPage(), pageBefore + 1,
                "The page number should advance by one");
        assertEquals(grid.pagination().firstRowOnPage(), lastRowBefore + 1,
                "Page " + (pageBefore + 1) + " should begin on the row after page "
                        + pageBefore + " ended");
        assertTrue(grid.pagination().firstRowOnPage() > firstRowBefore,
                "The row window should have moved forward");

        List<String> rowIdsAfter = grid.body().visibleRowIds();
        assertFalse(rowIdsAfter.isEmpty(), "The second page rendered no rows");
        assertFalse(rowIdsAfter.equals(rowIdsBefore),
                "The rendered rows are identical before and after paging, so the displayed "
                        + "data did not actually change");
    }

    @Test(description = "Previous-page navigation returns to the earlier row window")
    public void previousPageReturnsToTheEarlierWindow() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        List<String> pageOneRowIds = grid.body().visibleRowIds();

        assertFalse(grid.pagination().isPreviousEnabled(),
                "The previous-page button should be disabled on page 1");

        grid.pagination().goToNextPage();
        assertTrue(grid.pagination().isPreviousEnabled(),
                "The previous-page button should become enabled once past page 1");

        grid.pagination().goToPreviousPage();

        assertEquals(grid.pagination().currentPage(), 1, "Should be back on page 1");
        assertEquals(grid.body().visibleRowIds(), pageOneRowIds,
                "Returning to page 1 should show the same rows it showed before");
    }

    @Test(description = "Last-page and first-page navigation reach the ends of the dataset")
    public void lastAndFirstPageNavigationReachBothEnds() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int total = grid.pagination().totalRowCount();
        int pageSize = grid.pagination().pageSize();
        int expectedLastPage = (total + pageSize - 1) / pageSize;

        grid.pagination().goToLastPage();

        assertEquals(grid.pagination().currentPage(), expectedLastPage,
                "With " + total + " rows at " + pageSize + " per page, the last page should be "
                        + expectedLastPage);
        assertEquals(grid.pagination().lastRowOnPage(), total,
                "The last page should end on the final row of the dataset");
        assertFalse(grid.pagination().isNextEnabled(),
                "The next-page button should be disabled on the last page");

        grid.pagination().goToFirstPage();

        assertEquals(grid.pagination().currentPage(), 1, "Should return to page 1");
        assertFalse(grid.pagination().isFirstEnabled(),
                "The first-page button should be disabled on page 1");
    }

    @Test(description = "Changing the page size changes how many rows a page holds")
    public void changingPageSizeChangesRowsPerPage() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        List<Integer> offered = grid.pagination().availablePageSizes();
        assertTrue(offered.size() >= 2,
                "The page-size selector should offer at least two sizes, it offered " + offered);

        int currentSize = grid.pagination().pageSize();
        int newSize = offered.stream().filter(size -> size != currentSize).findFirst()
                .orElseThrow(() -> new AssertionError(
                        "No page size other than " + currentSize + " is offered: " + offered));

        grid.pagination().selectPageSize(newSize);

        assertEquals(grid.pagination().pageSize(), newSize,
                "The selector should report the newly chosen page size");
        assertEquals(grid.pagination().rowsOnCurrentPage(), newSize,
                "Page 1 should now hold " + newSize + " rows");
        assertEquals(grid.pagination().lastRowOnPage(), newSize,
                "The row summary should end at row " + newSize);
    }

    @Test(description = "The page count recalculates when the page size changes")
    public void pageCountRecalculatesAfterPageSizeChange() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int total = grid.pagination().totalRowCount();
        List<Integer> offered = grid.pagination().availablePageSizes();
        int smallest = offered.stream().min(Integer::compareTo).orElseThrow();

        grid.pagination().selectPageSize(smallest);
        grid.pagination().goToLastPage();

        int expectedLastPage = (total + smallest - 1) / smallest;
        assertEquals(grid.pagination().currentPage(), expectedLastPage,
                "At " + smallest + " rows per page, " + total + " rows should span "
                        + expectedLastPage + " pages");
    }
}
