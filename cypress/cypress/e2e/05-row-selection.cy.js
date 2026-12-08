const selectors = require('../support/selectors');

describe('AG Grid row selection', () => {
  beforeEach(() => {
    cy.openGrid();
  });

  it('starts with nothing selected', () => {
    cy.requireFeature('rowSelection');
    cy.get(selectors.selectedRows).should('have.length', 0);
    cy.get(selectors.row(0)).should('have.attr', 'aria-selected', 'false');
  });

  it('selects exactly the row whose checkbox is clicked', () => {
    cy.requireFeature('rowSelection');

    cy.selectGridRow(2);

    cy.get(selectors.selectedRows).should('have.length', 1);
    cy.get(selectors.row(2)).should('have.class', 'ag-row-selected');
    cy.get(selectors.row(0)).should('have.attr', 'aria-selected', 'false');
    cy.get(selectors.row(3)).should('have.attr', 'aria-selected', 'false');
  });

  it('selects several rows independently', () => {
    cy.requireFeature('rowSelection');

    [0, 2, 4].forEach((rowIndex) => cy.selectGridRow(rowIndex));

    cy.get(selectors.selectedRows).should('have.length', 3);
    cy.get(selectors.row(1)).should('have.attr', 'aria-selected', 'false');
  });

  it('clears a selection when the checkbox is clicked again', () => {
    cy.requireFeature('rowSelection');

    cy.selectGridRow(1);
    cy.deselectGridRow(1);

    cy.get(selectors.selectedRows).should('have.length', 0);
  });

  it('keeps the remaining rows selected when one is deselected', () => {
    cy.requireFeature('rowSelection');

    [0, 1, 2].forEach((rowIndex) => cy.selectGridRow(rowIndex));
    cy.deselectGridRow(1);

    cy.get(selectors.row(0)).should('have.attr', 'aria-selected', 'true');
    cy.get(selectors.row(2)).should('have.attr', 'aria-selected', 'true');
    cy.get(selectors.selectedRows).should('have.length', 2);
  });

  it('keeps the accessible state and the visual state in agreement', () => {
    cy.requireFeature('rowSelection');

    cy.selectGridRow(0);
    // A grid that styled a row as selected without telling assistive
    // technology, or the reverse, would fail here.
    cy.get(selectors.row(0))
      .should('have.attr', 'aria-selected', 'true')
      .and('have.class', 'ag-row-selected');
  });

  it('selects every row in the dataset from the header checkbox', () => {
    cy.requireFeature('rowSelection');

    cy.get(selectors.selectAllCheckbox).click();
    cy.get(selectors.selectedRows).should('have.length.greaterThan', 0);
    cy.get(selectors.row(0)).should('have.attr', 'aria-selected', 'true');

    // The harness reports the true total across the dataset, not just the
    // rendered window. The public demo offers no such counter.
    cy.document().then((doc) => {
      if (doc.querySelector(selectors.harnessSelectionCount)) {
        cy.gridReportedRowCount().then((reported) => {
          cy.get(selectors.harnessSelectionCount)
            .should('have.attr', 'data-count', String(reported));
        });
      }
    });

    cy.get(selectors.selectAllCheckbox).click();
    cy.get(selectors.selectedRows).should('have.length', 0);
  });
});
