const selectors = require('../support/selectors');

/**
 * Structural and accessibility checks on the rendered grid.
 *
 * This is where the Cypress suite earns its place rather than repeating the
 * Selenium one: assertions about DOM structure, ARIA roles and the shape of the
 * virtualised viewport are what an in-page runner reads most directly.
 */
describe('AG Grid rendering and structure', () => {
  beforeEach(() => {
    cy.openGrid();
  });

  it('renders a grid wrapper with the expected ARIA roles', () => {
    cy.get(selectors.gridRoot).should('be.visible');
    cy.get(`${selectors.gridRoot} [role="grid"], ${selectors.gridRoot} [role="treegrid"]`)
      .should('exist');
    cy.get(selectors.headerRow).should('have.length.greaterThan', 0);
    cy.get('div.ag-row[role="row"]').should('have.length.greaterThan', 0);
    cy.get('div.ag-cell[role="gridcell"]').should('have.length.greaterThan', 0);
  });

  it('renders every configured column with a visible, non-empty header', () => {
    const columns = Cypress.expose('columns');
    Object.values(columns).forEach((colId) => {
      cy.get(selectors.headerCell(colId)).should('exist');
      cy.get(selectors.headerLabel(colId))
        .should('be.visible')
        .invoke('text')
        .should('match', /\S/);
    });
  });

  it('marks every data column as sortable', () => {
    cy.get(selectors.headerCells).each(($header) => {
      const colId = $header.attr('col-id');
      if (colId && !colId.startsWith('ag-Grid-')) {
        cy.wrap($header).should('have.class', 'ag-header-cell-sortable');
      }
    });
  });

  it('exposes aria-sort on each data column, unsorted on load', () => {
    const columns = Cypress.expose('columns');
    Object.values(columns).forEach((colId) => {
      cy.get(selectors.headerCell(colId)).should('have.attr', 'aria-sort', 'none');
    });
  });

  it('virtualises its rows instead of rendering the whole dataset', () => {
    cy.gridReportedRowCount().then((reported) => {
      expect(reported, 'rows the grid reports').to.be.at.least(
        Cypress.expose('expectedRowCount')
      );
      cy.gridRenderedRowCount().then((rendered) => {
        expect(rendered, 'rows actually in the DOM').to.be.greaterThan(0);
        expect(
          rendered,
          `only part of the ${reported} rows should be in the DOM at once`
        ).to.be.lessThan(reported);
      });
    });
  });

  it('gives every rendered row a unique row-index and row-id', () => {
    cy.get(selectors.renderedRows).then(($rows) => {
      const indexes = [];
      const ids = [];
      $rows.each((_, row) => {
        indexes.push(row.getAttribute('row-index'));
        ids.push(row.getAttribute('row-id'));
      });
      expect(new Set(indexes).size, 'distinct row-index values').to.eq(indexes.length);
      expect(ids.filter((id) => id === null), 'rows missing a row-id').to.have.length(0);
      expect(new Set(ids).size, 'distinct row-id values').to.eq(ids.length);
    });
  });

  it('fills every cell of the key columns in the rendered rows', () => {
    const columns = Cypress.expose('columns');
    cy.gridRenderedRowCount().then((rowCount) => {
      [columns.text, columns.secondary, columns.numeric].forEach((colId) => {
        cy.gridColumnValues(colId).then((values) => {
          expect(values, `cells read from '${colId}'`).to.have.length(rowCount);
          values.forEach((value, index) => {
            expect(value, `row ${index} of '${colId}'`).to.match(/\S/);
          });
        });
      });
    });
  });
});
