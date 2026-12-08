package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import com.aggrid.qa.utilities.GridValues;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertNotNull;
import static org.testng.Assert.assertTrue;

/**
 * Data integrity checks that do not depend on sorting, filtering or paging:
 * the grid renders the expected columns, reports a plausible dataset size,
 * fills its cells, and keeps its own row-count reports consistent.
 */
public class DataValidationTest extends BaseTest {

    @Test(description = "The grid renders the columns the configuration expects")
    public void gridRendersTheExpectedColumns() {
        List<String> columnIds = grid.header().dataColumnIds();

        assertTrue(columnIds.size() >= 4,
                "Expected at least four data columns, found " + columnIds.size() + ": " + columnIds);

        for (String required : List.of(configuration.textColumn(),
                                       configuration.secondaryColumn(),
                                       configuration.languageColumn(),
                                       configuration.numericColumn())) {
            assertTrue(columnIds.contains(required),
                    "Column '" + required + "' is configured for target '"
                            + configuration.targetName() + "' but the grid renders " + columnIds);
        }
    }

    @Test(description = "Every rendered column header shows a non-empty title")
    public void everyColumnHeaderHasATitle() {
        for (String columnId : grid.header().dataColumnIds()) {
            String title = grid.header().headerTitle(columnId);
            assertTrue(!title.isBlank(),
                    "Column '" + columnId + "' renders an empty header title");
        }
    }

    @Test(description = "The grid reports at least the configured minimum number of rows")
    public void reportedRowCountMeetsTheConfiguredMinimum() {
        int reported = grid.body().reportedDataRowCount();

        assertTrue(reported >= configuration.minimumRowCount(),
                "The grid reports " + reported + " data rows through aria-rowcount, below the "
                        + "configured minimum of " + configuration.minimumRowCount());
    }

    @Test(description = "AG Grid virtualises its rows rather than rendering the whole dataset")
    public void gridVirtualisesItsRows() {
        int rendered = grid.body().renderedRowCount();
        int reported = grid.body().reportedDataRowCount();

        assertTrue(rendered > 0, "No rows rendered at all");
        assertTrue(rendered < reported,
                "The grid rendered " + rendered + " of " + reported + " rows. Equal counts would "
                        + "mean virtual scrolling is off, which changes how every other test in "
                        + "this suite must read the grid");
    }

    @Test(description = "Key columns hold a value in every rendered row")
    public void keyColumnsHaveValuesInEveryRenderedRow() {
        List<String> required = List.of(configuration.textColumn(),
                                        configuration.secondaryColumn(),
                                        configuration.numericColumn());

        int rowCount = grid.body().renderedRowCount();
        assertTrue(rowCount > 0, "No rows rendered");

        for (String columnId : required) {
            List<String> values = grid.body().visibleColumnValues(columnId);
            assertEquals(values.size(), rowCount,
                    "Column '" + columnId + "' produced " + values.size() + " cells for "
                            + rowCount + " rendered rows");
            for (int i = 0; i < values.size(); i++) {
                assertTrue(!values.get(i).isBlank(),
                        "Row " + i + " has an empty '" + columnId + "' cell");
            }
        }
    }

    @Test(description = "Every value in the numeric column parses as a number")
    public void numericColumnValuesAreAllNumeric() {
        String column = configuration.numericColumn();
        List<String> displayed = grid.body().visibleColumnValues(column);

        assertTrue(!displayed.isEmpty(), "No values read from column '" + column + "'");

        for (String value : displayed) {
            assertNotNull(GridValues.parseNumber(value),
                    "Column '" + column + "' is numeric but a cell displays '" + value
                            + "', which holds no parseable number");
        }
    }

    @Test(description = "The row counts AG Grid reports through different channels agree")
    public void rowCountsAgreeBetweenAriaAndPagination() {
        requireFeature("pagination");
        requireAvailable(grid.pagination().isAvailable(), "a live pagination panel");

        int fromPagination = grid.pagination().totalRowCount();
        int pageSize = grid.pagination().pageSize();
        int renderedOnPage = grid.body().renderedRowCount();

        assertTrue(fromPagination > 0, "The pagination panel reports no rows");
        assertTrue(renderedOnPage <= pageSize,
                "The grid rendered " + renderedOnPage + " rows on a page sized " + pageSize);

        // aria-rowcount reflects the current page when pagination is active, so
        // the two figures are compared against the page, not against each other.
        int fromAria = grid.body().reportedDataRowCount();
        assertTrue(fromAria == fromPagination || fromAria == pageSize,
                "aria-rowcount reports " + fromAria + " which matches neither the dataset total ("
                        + fromPagination + ") nor the page size (" + pageSize + ")");
    }

    @Test(description = "A cell read by row index matches the same cell read by column scan")
    public void cellReadsAreConsistentAcrossAccessPaths() {
        String column = configuration.textColumn();
        List<String> columnValues = grid.body().visibleColumnValues(column);
        assertTrue(columnValues.size() >= 3, "Need at least three rendered rows");

        for (int rowIndex = 0; rowIndex < 3; rowIndex++) {
            assertEquals(grid.body().cellText(rowIndex, column), columnValues.get(rowIndex),
                    "Reading row " + rowIndex + " of column '" + column + "' directly disagrees "
                            + "with reading it from the column scan");
        }
    }
}
