/**
 * AG Grid DOM selectors, in one place.
 *
 * Verified against AG Grid 36.3.0 on 2026-12-08, against both the public demo
 * and the local harness. The same policy as the Selenium module: ARIA and
 * semantic attributes first, documented AG Grid classes second, `data-ref`
 * only where nothing better exists. AG Grid's generated ids (`ag-41`,
 * `ag-5-input`) are never used, because they are allocated by construction
 * order and shift whenever the grid configuration changes.
 */
const selectors = {
  gridRoot: 'div.ag-root-wrapper',
  loadingOverlay: 'div.ag-overlay-loading-center',

  headerRow: 'div.ag-header-row',
  // Column headers only. The floating-filter row is also built from
  // `.ag-header-cell[col-id]` elements, so it must be excluded or a plain
  // header query returns every column twice -- once as a header and once as a
  // filter cell, which is not sortable and has no title.
  headerCells: 'div.ag-header-cell[col-id]:not(.ag-floating-filter)',
  headerCell: (colId) => `div.ag-header-cell[col-id="${colId}"]`,
  headerLabel: (colId) => `div.ag-header-cell[col-id="${colId}"] span.ag-header-cell-text`,
  headerClickTarget: (colId) =>
    `div.ag-header-cell[col-id="${colId}"] div.ag-header-cell-label`,

  renderedRows: 'div.ag-row[row-index]',
  row: (rowIndex) => `div.ag-row[row-index="${rowIndex}"]`,
  cell: (rowIndex, colId) =>
    `div.ag-row[row-index="${rowIndex}"] div.ag-cell[col-id="${colId}"]`,
  cellsInColumn: (colId) => `div.ag-row[row-index] div.ag-cell[col-id="${colId}"]`,
  selectedRows: 'div.ag-row.ag-row-selected',

  // The visible 16x16 box. AG Grid renders the real <input> transparent, so the
  // input itself is never clickable from a test's point of view.
  rowCheckbox: (rowIndex) =>
    `div.ag-row[row-index="${rowIndex}"] div.ag-selection-checkbox div.ag-checkbox-input-wrapper`,
  selectAllCheckbox:
    'div.ag-header-cell[col-id="ag-Grid-SelectionColumn"] div.ag-checkbox-input-wrapper',

  pagingPanel: 'div.ag-paging-panel',
  pagingNext: 'div.ag-paging-button[data-ref="btNext"]',
  pagingPrevious: 'div.ag-paging-button[data-ref="btPrevious"]',
  pagingFirst: 'div.ag-paging-button[data-ref="btFirst"]',
  pagingLast: 'div.ag-paging-button[data-ref="btLast"]',
  pagingCurrent: 'div.ag-paging-number[data-ref="lbCurrentInput"] input',
  pagingFirstRow: 'span[data-ref="lbFirstRowOnPage"]',
  pagingLastRow: 'span[data-ref="lbLastRowOnPage"]',
  pagingRowCount: 'span[data-ref="lbRecordCount"]',
  pageSizePicker: 'span.ag-paging-page-size div.ag-picker-field-wrapper',
  pageSizeDisplay: 'span.ag-paging-page-size div.ag-picker-field-display',
  selectListItems: 'div.ag-select-list div.ag-list-item',

  quickFilter: 'input[data-test="quick-filter"], input.ag-toolbar-input-field',
  // A number column's floating filter holds two inputs: the visible numeric
  // one, and a disabled text input carrying `ag-hidden` that AG Grid swaps in
  // for range filters. Excluding the hidden wrapper picks the right one.
  floatingFilterInput: (colId) =>
    `div.ag-header-row-filter div.ag-header-cell.ag-floating-filter[col-id="${colId}"] ` +
    `div.ag-floating-filter-input > div:not(.ag-hidden) input.ag-input-field-input`,
  filterActive: (colId) => `div.ag-header-cell[col-id="${colId}"] .ag-filter-active`,

  harnessClearFilters: '[data-test="clear-filters"]',
  harnessClearSort: '[data-test="clear-sort"]',
  harnessDeselectAll: '[data-test="deselect-all"]',
  harnessSelectionCount: '[data-test="selection-count"]',
};

module.exports = selectors;
