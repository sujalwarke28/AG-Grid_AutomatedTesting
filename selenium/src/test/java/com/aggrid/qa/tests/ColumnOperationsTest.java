package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertTrue;

/**
 * Column-level operations: which columns are sortable, and column resizing.
 *
 * <p>Column hiding and reordering are deliberately absent. Both are driven
 * through AG Grid's sidebar tool panel, which the public demo provides and the
 * local harness (AG Grid Community) does not, so a test for them would be
 * skipped on one target and would be the only test in the suite unable to run
 * on both. The gap is recorded in documentation/TEST_PLAN.md rather than
 * papered over with a test that never really runs.
 */
public class ColumnOperationsTest extends BaseTest {

    @Test(description = "Every data column advertises itself as sortable")
    public void allDataColumnsAreSortable() {
        List<String> columnIds = grid.header().dataColumnIds();
        assertTrue(!columnIds.isEmpty(), "No data columns found");

        for (String columnId : columnIds) {
            assertTrue(grid.header().isSortable(columnId),
                    "Column '" + columnId + "' does not carry AG Grid's "
                            + "'ag-header-cell-sortable' class, so a user cannot sort by it");
        }
    }

    @Test(description = "Dragging a column's resize handle widens that column")
    public void draggingTheResizeHandleWidensTheColumn() {
        String column = configuration.textColumn();

        int widthBefore = grid.header().columnWidth(column);
        assertTrue(widthBefore > 0, "Column '" + column + "' reported a width of " + widthBefore);

        int dragBy = 80;
        grid.header().resizeColumn(column, dragBy);

        int widthAfter = waits.until(driver -> {
            int current = grid.header().columnWidth(column);
            return current != widthBefore ? current : null;
        }, "column '" + column + "' width to change from " + widthBefore + "px");

        assertTrue(widthAfter > widthBefore,
                "Dragging the resize handle " + dragBy + "px to the right should widen column '"
                        + column + "' but its width went from " + widthBefore + "px to "
                        + widthAfter + "px");
    }

    @Test(description = "Column widths are unaffected by sorting")
    public void sortingDoesNotChangeColumnWidths() {
        String column = configuration.textColumn();
        int widthBefore = grid.header().columnWidth(column);

        grid.header().clickHeader(column);

        assertEquals(grid.header().columnWidth(column), widthBefore,
                "Sorting column '" + column + "' changed its width, which would mean the header "
                        + "layout is being recomputed when only the row order should change");
    }
}
