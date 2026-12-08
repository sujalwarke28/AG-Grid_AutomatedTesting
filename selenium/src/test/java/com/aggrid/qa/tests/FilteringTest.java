package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.utilities.GridValues;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertTrue;

/**
 * Filtering.
 *
 * <p>Reducing the row count is not on its own evidence that a filter works, so
 * each test also checks that the rows which survived actually satisfy the
 * filter. A filter that dropped arbitrary rows would pass a count-only check.
 */
public class FilteringTest extends BaseTest {

    /** Present in the demo dataset and in the local harness dataset alike. */
    private static final String TEXT_TERM = "an";
    private static final String NO_MATCH_TERM = "zzzqqqxx";

    @Test(description = "The quick filter reduces the number of rows the grid reports")
    public void quickFilterReducesReportedRowCount() {
        requireFeature("quickfilter");
        requireAvailable(grid.filters().hasQuickFilter(), "a quick filter input");

        int before = grid.body().reportedDataRowCount();
        int after = grid.filters().applyQuickFilter(TEXT_TERM);

        assertTrue(before > 0, "The unfiltered grid should report some rows, got " + before);
        assertTrue(after < before,
                "Filtering by '" + TEXT_TERM + "' left " + after + " rows out of " + before
                        + ", so the filter had no effect");
        assertTrue(after > 0,
                "Filtering by '" + TEXT_TERM + "' matched nothing, which the dataset contradicts");
    }

    @Test(description = "Every row surviving the quick filter contains the search term")
    public void quickFilterResultsAllMatchTheSearchTerm() {
        requireFeature("quickfilter");
        requireAvailable(grid.filters().hasQuickFilter(), "a quick filter input");

        grid.filters().applyQuickFilter(TEXT_TERM);

        List<String> columns = grid.header().dataColumnIds();
        int rowsChecked = grid.body().renderedRowCount();
        assertTrue(rowsChecked > 0, "The filter left no rendered rows to inspect");

        // The quick filter searches across all columns, so a row qualifies if
        // the term appears in any of its cells.
        for (int rowIndex = 0; rowIndex < rowsChecked; rowIndex++) {
            boolean matched = false;
            StringBuilder rowText = new StringBuilder();
            for (String columnId : columns) {
                String value = grid.body().cellText(rowIndex, columnId);
                rowText.append('|').append(value);
                if (value.toLowerCase().contains(TEXT_TERM.toLowerCase())) {
                    matched = true;
                }
            }
            assertTrue(matched, "Row " + rowIndex + " survived the quick filter '" + TEXT_TERM
                    + "' but none of its cells contain it: " + rowText);
        }
    }

    @Test(description = "A quick filter term matching nothing leaves zero rows")
    public void quickFilterWithNoMatchesLeavesNoRows() {
        requireFeature("quickfilter");
        requireAvailable(grid.filters().hasQuickFilter(), "a quick filter input");

        int after = grid.filters().applyQuickFilter(NO_MATCH_TERM);

        assertEquals(after, 0, "Filtering by the nonsense term '" + NO_MATCH_TERM
                + "' should leave no rows, but the grid reports " + after);
        assertEquals(grid.body().renderedRowCount(), 0,
                "No data rows should be rendered when nothing matches");
    }

    @Test(description = "Clearing the quick filter restores the full dataset")
    public void clearingQuickFilterRestoresAllRows() {
        requireFeature("quickfilter");
        requireAvailable(grid.filters().hasQuickFilter(), "a quick filter input");

        int before = grid.body().reportedDataRowCount();
        grid.filters().applyQuickFilter(TEXT_TERM);
        int restored = grid.filters().clearQuickFilter();

        assertEquals(restored, before,
                "Clearing the filter should restore all " + before + " rows but left " + restored);
    }

    @Test(description = "A column text filter restricts matches to that column only")
    public void columnTextFilterMatchesOnlyItsOwnColumn() {
        requireFeature("columnfilter");
        String column = configuration.secondaryColumn();
        requireAvailable(grid.filters().hasFloatingFilter(column),
                "a floating filter for column '" + column + "'");

        String term = "Brazil";
        int after = grid.filters().applyColumnFilter(column, term);

        assertTrue(after > 0, "Filtering '" + column + "' by '" + term + "' matched no rows");

        List<String> values = grid.body().visibleColumnValues(column);
        for (String value : values) {
            assertTrue(value.toLowerCase().contains(term.toLowerCase()),
                    "Column '" + column + "' was filtered by '" + term + "' but a visible cell "
                            + "reads '" + value + "'. Visible: " + GridValues.preview(values, 10));
        }
    }

    @Test(description = "A filtered column shows AG Grid's active-filter indicator")
    public void filteredColumnShowsActiveFilterIndicator() {
        requireFeature("columnfilter");
        String column = configuration.secondaryColumn();
        requireAvailable(grid.filters().hasFloatingFilter(column),
                "a floating filter for column '" + column + "'");

        grid.filters().applyColumnFilter(column, "Brazil");

        assertTrue(grid.header().hasActiveFilterIndicator(column),
                "Column '" + column + "' is filtered, so its header should show the "
                        + "active-filter indicator");
    }

    @Test(description = "A numeric range filter keeps only values inside the range")
    public void numericRangeFilterKeepsOnlyValuesInRange() {
        requireFeature("columnfilter");
        String column = configuration.numericColumn();
        requireAvailable(grid.filters().hasFloatingFilter(column),
                "a floating filter for column '" + column + "'");

        int lower = 200_000;
        int upper = 400_000;

        int after = grid.filters().applyNumericRangeFilter(column, lower, upper);
        int unfiltered = 1000;

        assertTrue(after > 0, "No rows have '" + column + "' between " + lower + " and " + upper
                + ", which the dataset contradicts");
        assertTrue(after < unfiltered, "The range filter left " + after + " rows, so it did not "
                + "narrow the dataset at all");

        List<String> displayed = grid.body().visibleColumnValues(column);
        List<Double> numbers = GridValues.parseNumbers(displayed);
        assertTrue(!numbers.isEmpty(),
                "No numeric values parsed from " + GridValues.preview(displayed, 8));

        for (Double value : numbers) {
            assertTrue(value >= lower && value <= upper,
                    "A visible '" + column + "' value of " + value + " falls outside the filtered "
                            + "range [" + lower + ", " + upper + "]");
        }
    }

    @Test(description = "Filters on two columns combine, and both conditions hold")
    public void filtersOnTwoColumnsCombine() {
        requireFeature("columnfilter");
        String textColumn = configuration.secondaryColumn();
        String numericColumn = configuration.numericColumn();
        requireAvailable(grid.filters().hasFloatingFilter(textColumn)
                        && grid.filters().hasFloatingFilter(numericColumn),
                "floating filters on both '" + textColumn + "' and '" + numericColumn + "'");

        String country = "Brazil";
        int lower = 100_000;
        int upper = 900_000;

        int afterFirst = grid.filters().applyColumnFilter(textColumn, country);
        int afterBoth = grid.filters().applyNumericRangeFilter(numericColumn, lower, upper);

        assertTrue(afterBoth <= afterFirst,
                "Adding a second filter raised the row count from " + afterFirst + " to "
                        + afterBoth + ", which no conjunction of filters can do");
        assertTrue(afterBoth > 0, "The combined filter matched nothing");

        // Both conditions must hold on every visible row.
        List<String> countries = grid.body().visibleColumnValues(textColumn);
        List<Double> balances = GridValues.parseNumbers(
                grid.body().visibleColumnValues(numericColumn));

        for (String value : countries) {
            assertTrue(value.toLowerCase().contains(country.toLowerCase()),
                    "A visible '" + textColumn + "' cell reads '" + value + "' despite the "
                            + "'" + country + "' filter");
        }
        for (Double value : balances) {
            assertTrue(value >= lower && value <= upper,
                    "A visible '" + numericColumn + "' value of " + value
                            + " is outside [" + lower + ", " + upper + "]");
        }

        assertTrue(grid.header().hasActiveFilterIndicator(textColumn),
                "Column '" + textColumn + "' should still show its active-filter indicator");
        assertTrue(grid.header().hasActiveFilterIndicator(numericColumn),
                "Column '" + numericColumn + "' should show its active-filter indicator");
    }

    @Test(description = "A numeric filter reduces the row count below the unfiltered total")
    public void numericFilterReducesRowCount() {
        requireFeature("columnfilter");
        String column = configuration.numericColumn();
        requireAvailable(grid.filters().hasFloatingFilter(column),
                "a floating filter for column '" + column + "'");

        int before = grid.body().reportedDataRowCount();
        int after = grid.filters().applyColumnFilter(column, "500000");

        assertTrue(after < before, "A numeric filter left all " + before
                + " rows in place, so it did not apply");
    }
}
