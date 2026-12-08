package com.aggrid.qa.tests;

import com.aggrid.qa.base.BaseTest;
import org.testng.annotations.Test;

import java.util.List;

import static org.testng.Assert.assertEquals;
import static org.testng.Assert.assertFalse;
import static org.testng.Assert.assertTrue;

/**
 * Row selection.
 *
 * <p>Selection is verified through the row's {@code aria-selected} attribute
 * <em>and</em> AG Grid's {@code ag-row-selected} class. The page object fails
 * if the two disagree, which catches a grid that styles a row as selected
 * without telling assistive technology, or the reverse.
 */
public class RowSelectionTest extends BaseTest {

    @Test(description = "No rows are selected on a freshly reset grid")
    public void noRowsSelectedInitially() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        assertEquals(grid.selection().selectedRowCount(), 0,
                "A freshly reset grid should have no selected rows");
        assertFalse(grid.selection().isRowSelected(0),
                "The first row should not be selected initially");
    }

    @Test(description = "Clicking one row's checkbox selects exactly that row")
    public void selectingASingleRowSelectsOnlyThatRow() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        grid.selection().selectRow(2);

        assertTrue(grid.selection().isRowSelected(2), "Row 2 should be selected");
        assertEquals(grid.selection().selectedRowCount(), 1,
                "Exactly one row should be selected");
        assertFalse(grid.selection().isRowSelected(0), "Row 0 should remain unselected");
        assertFalse(grid.selection().isRowSelected(3), "Row 3 should remain unselected");
    }

    @Test(description = "Several rows can be selected at once")
    public void selectingMultipleRowsSelectsAllOfThem() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        List<Integer> rows = List.of(0, 2, 4);
        grid.selection().selectRows(rows);

        for (int rowIndex : rows) {
            assertTrue(grid.selection().isRowSelected(rowIndex),
                    "Row " + rowIndex + " should be selected");
        }
        assertEquals(grid.selection().selectedRowCount(), rows.size(),
                "Exactly " + rows.size() + " rows should be selected");
        assertFalse(grid.selection().isRowSelected(1),
                "Row 1 was never clicked and should remain unselected");
    }

    @Test(description = "Clicking a selected row's checkbox again deselects it")
    public void deselectingARowClearsItsSelection() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        grid.selection().selectRow(1);
        assertTrue(grid.selection().isRowSelected(1), "Row 1 should be selected first");

        grid.selection().deselectRow(1);

        assertFalse(grid.selection().isRowSelected(1), "Row 1 should now be deselected");
        assertEquals(grid.selection().selectedRowCount(), 0,
                "No rows should remain selected");
    }

    @Test(description = "Deselecting one of several rows leaves the others selected")
    public void deselectingOneRowLeavesTheOthersSelected() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        grid.selection().selectRows(List.of(0, 1, 2));
        grid.selection().deselectRow(1);

        assertTrue(grid.selection().isRowSelected(0), "Row 0 should still be selected");
        assertFalse(grid.selection().isRowSelected(1), "Row 1 should be deselected");
        assertTrue(grid.selection().isRowSelected(2), "Row 2 should still be selected");
        assertEquals(grid.selection().selectedRowCount(), 2,
                "Two rows should remain selected");
    }

    @Test(description = "The header checkbox selects rows, and clicking it again clears them")
    public void headerCheckboxSelectsAndClearsRows() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasHeaderSelectAllCheckbox(),
                "a select-all checkbox in the header");

        assertEquals(grid.selection().selectedRowCount(), 0, "Nothing should be selected first");

        grid.selection().toggleSelectAll();

        int selectedRendered = grid.selection().selectedRowCount();
        assertTrue(selectedRendered > 0,
                "Select-all should mark the rendered rows as selected, it marked " + selectedRendered);
        assertTrue(grid.selection().isRowSelected(0),
                "The first row should be selected after select-all");

        // The harness exposes the true total across the dataset, not just the
        // rendered window. The live demo does not, so this part is conditional.
        Integer harnessTotal = grid.selection().harnessSelectionCount();
        if (harnessTotal != null) {
            assertEquals(harnessTotal.intValue(), grid.body().reportedDataRowCount(),
                    "Select-all should select every row the grid reports, not only the "
                            + "rendered ones");
        }

        grid.selection().toggleSelectAll();
        assertEquals(grid.selection().selectedRowCount(), 0,
                "Clicking the header checkbox again should clear the selection");
    }

    @Test(description = "Selection survives scrolling the virtualised row window")
    public void selectionSurvivesScrolling() {
        requireFeature("rowselection");
        requireAvailable(grid.selection().hasSelectionCheckboxes(), "row selection checkboxes");

        grid.selection().selectRow(0);
        assertTrue(grid.selection().isRowSelected(0), "Row 0 should be selected");

        // Scrolls far enough that row 0 is recycled out of the DOM and back in.
        grid.body().collectColumnValues(configuration.textColumn(), 80);
        grid.body().scrollToTop();

        assertTrue(grid.selection().isRowSelected(0),
                "Row 0 should still be selected after being scrolled out of the DOM and back, "
                        + "because AG Grid holds selection in its row model, not in the element");
    }
}
