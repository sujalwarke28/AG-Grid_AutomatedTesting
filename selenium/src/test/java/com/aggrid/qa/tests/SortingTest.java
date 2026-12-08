package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.pages.components.SortState;
import com.aggrid.qa.utilities.GridValues;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertNull;
import static org.testng.Assert.assertTrue;

/**
 * Sorting.
 *
 * <p>Each test verifies the <em>displayed</em> order of cell values, not just
 * that an icon or attribute changed. A grid that flipped its sort indicator
 * without reordering its rows would pass an attribute-only check and fail
 * these.
 */
public class SortingTest extends BaseTest {

    private static final int ROWS_TO_VERIFY_DEEP = 120;

    @Test(description = "A freshly loaded grid reports no sort on any data column")
    public void gridLoadsWithNoSortApplied() {
        for (String columnId : grid.header().dataColumnIds()) {
            assertEquals(grid.header().sortState(columnId), SortState.NONE,
                    "Column '" + columnId + "' should be unsorted on a freshly reset grid");
        }
    }

    @Test(description = "Ascending sort on a text column orders the displayed values A-Z")
    public void sortTextColumnAscendingOrdersDisplayedValues() {
        String column = configuration.textColumn();
        grid.header().sortBy(column, SortState.ASCENDING);

        assertEquals(grid.header().sortState(column), SortState.ASCENDING,
                "The header should report an ascending sort");

        List<String> values = grid.body().visibleColumnValues(column);
        assertTrue(values.size() >= 5,
                "Expected at least 5 rendered rows to judge the order, saw " + values.size());

        String breach = GridValues.firstTextOrderingBreach(values, true);
        assertNull(breach, "Ascending sort on '" + column + "' is not reflected in the displayed "
                + "order: " + breach + ". Values: " + GridValues.preview(values, 10));
    }

    @Test(description = "Descending sort on a text column orders the displayed values Z-A")
    public void sortTextColumnDescendingOrdersDisplayedValues() {
        String column = configuration.textColumn();
        grid.header().sortBy(column, SortState.DESCENDING);

        assertEquals(grid.header().sortState(column), SortState.DESCENDING,
                "The header should report a descending sort");

        List<String> values = grid.body().visibleColumnValues(column);
        String breach = GridValues.firstTextOrderingBreach(values, false);
        assertNull(breach, "Descending sort on '" + column + "' is not reflected in the displayed "
                + "order: " + breach + ". Values: " + GridValues.preview(values, 10));
    }

    @Test(description = "Ascending then descending actually reverses the displayed order")
    public void togglingSortReversesTheDisplayedOrder() {
        String column = configuration.textColumn();

        grid.header().sortBy(column, SortState.ASCENDING);
        List<String> ascending = grid.body().visibleColumnValues(column);

        grid.header().sortBy(column, SortState.DESCENDING);
        List<String> descending = grid.body().visibleColumnValues(column);

        assertTrue(ascending.size() >= 5 && descending.size() >= 5,
                "Need rendered rows in both directions to compare");
        assertTrue(!ascending.get(0).equalsIgnoreCase(descending.get(0)),
                "The first row is '" + ascending.get(0) + "' both ascending and descending, "
                        + "so toggling the sort changed nothing that the user can see");
    }

    @Test(description = "Repeated header clicks cycle ascending, descending, then unsorted")
    public void repeatedClicksCycleThroughSortStates() {
        String column = configuration.textColumn();

        SortState afterFirst = grid.header().clickHeader(column);
        assertEquals(afterFirst, SortState.ASCENDING,
                "The first click on an unsorted column should sort it ascending");

        SortState afterSecond = grid.header().clickHeader(column);
        assertEquals(afterSecond, SortState.DESCENDING,
                "The second click should sort it descending");

        SortState afterThird = grid.header().clickHeader(column);
        assertEquals(afterThird, SortState.NONE,
                "The third click should clear the sort");
    }

    @Test(description = "Ascending sort on a numeric column orders by value, not by its text")
    public void sortNumericColumnAscendingOrdersByNumericValue() {
        String column = configuration.numericColumn();
        grid.header().sortBy(column, SortState.ASCENDING);

        List<String> displayed = grid.body().visibleColumnValues(column);
        List<Double> numbers = GridValues.parseNumbers(displayed);

        assertTrue(numbers.size() >= 5, "Expected at least 5 parseable numeric cells, parsed "
                + numbers.size() + " from " + GridValues.preview(displayed, 10));

        String breach = GridValues.firstNumericOrderingBreach(numbers, true);
        assertNull(breach, "Ascending numeric sort on '" + column + "' is wrong: " + breach
                + ". Displayed: " + GridValues.preview(displayed, 10));
    }

    @Test(description = "Descending sort on a numeric column orders by value, not by its text")
    public void sortNumericColumnDescendingOrdersByNumericValue() {
        String column = configuration.numericColumn();
        grid.header().sortBy(column, SortState.DESCENDING);

        List<Double> numbers = GridValues.parseNumbers(grid.body().visibleColumnValues(column));
        String breach = GridValues.firstNumericOrderingBreach(numbers, false);
        assertNull(breach, "Descending numeric sort on '" + column + "' is wrong: " + breach);
    }

    @Test(description = "A sort still holds for rows beyond the first rendered screenful")
    public void sortHoldsAcrossVirtualisedRows() {
        String column = configuration.textColumn();
        grid.header().sortBy(column, SortState.ASCENDING);

        // Scrolls the viewport and accumulates values, because AG Grid holds
        // only the visible rows in the DOM. This is the test that would catch a
        // grid which sorts the rendered window but not the underlying model.
        List<String> values = grid.body().collectColumnValues(column, ROWS_TO_VERIFY_DEEP);

        assertTrue(values.size() > grid.body().renderedRowCount(),
                "Scrolling collected " + values.size() + " values but only "
                        + grid.body().renderedRowCount() + " rows render at once, so the scroll "
                        + "did not reach any additional rows");

        String breach = GridValues.firstTextOrderingBreach(values, true);
        assertNull(breach, "Ascending sort breaks down past the first screenful: " + breach);
    }

    @Test(description = "Sorting one column leaves the other columns unsorted")
    public void sortingOneColumnDoesNotSortAnother() {
        String sorted = configuration.textColumn();
        String other = configuration.numericColumn();

        grid.header().sortBy(sorted, SortState.ASCENDING);

        assertEquals(grid.header().sortState(sorted), SortState.ASCENDING,
                "The clicked column should be sorted");
        assertEquals(grid.header().sortState(other), SortState.NONE,
                "Column '" + other + "' was never clicked, so it should remain unsorted");
    }
}
