const selectors = require('../support/selectors');

/**
 * Network-level checks, which are the clearest reason this project runs Cypress
 * alongside Selenium rather than instead of it.
 *
 * Cypress executes inside the page and can observe and stub the application's
 * own HTTP traffic. That makes two things testable which the Selenium suite
 * cannot reach:
 *
 *   1. that the grid's rendered contents really come from the data it fetched,
 *      rather than from anything cached or hard-coded;
 *   2. how the grid behaves when that request fails or returns nothing — a
 *      state no amount of clicking from outside the browser can produce.
 *
 * These specs need the local harness, which fetches its rows over HTTP from a
 * endpoint this project controls. They are skipped against the public demo,
 * whose data is bundled into its JavaScript.
 */
describe('AG Grid data contract and failure handling', () => {
  const localOnly = () => {
    if (Cypress.expose('targetName') !== 'local') {
      cy.log(
        "NOT VERIFIED on target 'remote': the public demo bundles its data into " +
          'its JavaScript, so there is no data request to intercept.'
      );
      return false;
    }
    return true;
  };

  it('renders exactly the rows the data request returned', function () {
    if (!localOnly()) {
      this.skip();
    }

    cy.intercept('GET', '**/data/employees.json').as('rowData');
    cy.openGrid();
    cy.wait('@rowData').then((interception) => {
      const rows = interception.response.body;
      expect(rows, 'the payload the grid received').to.be.an('array');

      cy.gridReportedRowCount().should('eq', rows.length);

      // The first rendered row must match the first record in the payload.
      const columns = Cypress.expose('columns');
      cy.get(selectors.cell(0, columns.text)).should('have.text', rows[0].name);
      cy.get(selectors.cell(0, columns.secondary)).should('have.text', rows[0].country);
    });
  });

  it('shows the no-rows overlay when the data request returns an empty set', function () {
    if (!localOnly()) {
      this.skip();
    }

    cy.intercept('GET', '**/data/employees.json', { statusCode: 200, body: [] }).as('empty');
    cy.visit(Cypress.expose('appPath'));
    cy.wait('@empty');

    cy.get(selectors.gridRoot).should('be.visible');
    cy.get(selectors.renderedRows).should('have.length', 0);
    // AG Grid's own empty-state overlay. Asserted on the message the user
    // actually sees rather than on an internal class name: AG Grid 36 renders
    // this overlay without the `ag-overlay-no-rows-center` class that earlier
    // releases used, and the visible message is the stable contract.
    cy.get('div.ag-overlay').should('be.visible').and('contain.text', 'No Rows');
  });

  it('keeps the grid shell intact when the data request fails', function () {
    if (!localOnly()) {
      this.skip();
    }

    cy.intercept('GET', '**/data/employees.json', { statusCode: 500, body: {} }).as('failed');
    cy.visit(Cypress.expose('appPath'));
    cy.wait('@failed');

    // The grid must still render its chrome rather than collapsing: the headers
    // stay, and no rows appear. This documents the application's actual
    // behaviour on a backend failure.
    cy.get(selectors.gridRoot).should('be.visible');
    cy.get(selectors.headerCells).should('have.length.greaterThan', 0);
    cy.get(selectors.renderedRows).should('have.length', 0);
  });

  it('serves a data API whose paging and sorting agree with its own contract', function () {
    if (!localOnly()) {
      this.skip();
    }

    // Exercises the endpoint JMeter measures, so a performance run can never be
    // measuring a route that returns the wrong thing.
    cy.request('/api/rows?page=1&size=10&sortBy=name&sortDir=asc').then((response) => {
      expect(response.status).to.eq(200);
      expect(response.body.rows, 'rows on one page').to.have.length(10);
      expect(response.body.total, 'dataset total').to.eq(Cypress.expose('expectedRowCount'));
      expect(response.body.page).to.eq(1);

      const names = response.body.rows.map((row) => row.name);
      const sorted = [...names].sort((a, b) => a.localeCompare(b));
      expect(names, 'the API should return rows already sorted').to.deep.eq(sorted);
    });

    cy.request('/api/health').its('body.status').should('eq', 'ok');
  });
});
