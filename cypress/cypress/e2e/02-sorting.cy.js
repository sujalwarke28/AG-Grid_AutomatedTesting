const selectors = require('../support/selectors');
const { parseNumber, firstOrderingBreach } = require('../support/values');

describe('AG Grid sorting', () => {
  const columns = () => Cypress.expose('columns');

  beforeEach(() => {
    cy.openGrid();
  });

  it('sorts a text column ascending and reorders the displayed values', () => {
    const colId = columns().text;
    cy.sortColumn(colId, 'ascending');
    cy.assertColumnOrdered(colId, true);
  });

  it('sorts a text column descending and reorders the displayed values', () => {
    const colId = columns().text;
    cy.sortColumn(colId, 'descending');
    cy.assertColumnOrdered(colId, false);
  });

  it('cycles ascending, descending and unsorted on repeated header clicks', () => {
    const colId = columns().text;

    cy.clickColumnHeader(colId);
    cy.get(selectors.headerCell(colId)).should('have.attr', 'aria-sort', 'ascending');

    cy.clickColumnHeader(colId);
    cy.get(selectors.headerCell(colId)).should('have.attr', 'aria-sort', 'descending');

    cy.clickColumnHeader(colId);
    cy.get(selectors.headerCell(colId)).should('have.attr', 'aria-sort', 'none');
  });

  it('sorts a numeric column by value rather than by its formatted text', () => {
    const colId = columns().numeric;
    cy.sortColumn(colId, 'ascending');
    // assertColumnOrdered compares numerically when every cell parses as a
    // number, so a column formatted as currency is still ordered by value.
    cy.assertColumnOrdered(colId, true);
  });

  it('actually reverses the top row when the sort direction flips', () => {
    const colId = columns().text;

    cy.sortColumn(colId, 'ascending');
    cy.assertColumnOrdered(colId, true);
    cy.gridColumnValues(colId).then((ascending) => {
      cy.sortColumn(colId, 'descending');
      cy.assertColumnOrdered(colId, false);
      cy.gridColumnValues(colId).then((descending) => {
        expect(
          descending[0].toLowerCase(),
          'the first row should differ between ascending and descending'
        ).to.not.eq(ascending[0].toLowerCase());
      });
    });
  });

  it('leaves the other columns unsorted when one column is sorted', () => {
    const { text, numeric } = columns();
    cy.sortColumn(text, 'ascending');
    cy.get(selectors.headerCell(numeric)).should('have.attr', 'aria-sort', 'none');
  });
});
