const selectors = require('../support/selectors');
const { parseNumber } = require('../support/values');

describe('AG Grid filtering', () => {
  const columns = () => Cypress.expose('columns');
  const TERM = 'an';
  const NO_MATCH = 'zzzqqqxx';

  beforeEach(() => {
    cy.openGrid();
  });

  it('narrows the dataset when a quick filter term is typed', () => {
    cy.requireFeature('quickFilter');

    cy.gridReportedRowCount().then((before) => {
      cy.applyQuickFilter(TERM);
      cy.gridReportedRowCount().then((after) => {
        expect(after, `rows left after filtering by '${TERM}'`).to.be.lessThan(before);
        expect(after, 'the term exists in the dataset, so some rows must match')
          .to.be.greaterThan(0);
      });
    });
  });

  it('leaves only rows that genuinely contain the quick filter term', () => {
    cy.requireFeature('quickFilter');
    // AG Grid's quick filter searches a row's underlying data, not its
    // rendered cells. On a grid that hides some of its columns a row can
    // therefore match on a value the user cannot see, and asserting on the
    // visible text would be asserting something untrue. This check runs only
    // where every column is on screen.
    cy.requireFeature('allColumnsVisible');
    cy.applyQuickFilter(TERM);

    cy.get(selectors.renderedRows).should('have.length.greaterThan', 0);
    cy.get(selectors.renderedRows).each(($row) => {
      const text = $row.text().toLowerCase();
      expect(text, 'the row text should contain the search term').to.contain(
        TERM.toLowerCase()
      );
    });
  });

  // A function expression, not an arrow, so Mocha's `this.skip()` is available.
  it('matches rows the user cannot fully see when columns are hidden', function () {
    cy.requireFeature('quickFilter');
    if (Cypress.expose('features').allColumnsVisible) {
      cy.log('Not applicable: this target shows every column.');
      this.skip();
    }
    // The counterpart of the test above. Where columns are hidden, the filter
    // must still narrow the dataset even though the match may be invisible --
    // which documents the behaviour rather than treating it as a defect.
    cy.gridReportedRowCount().then((before) => {
      cy.applyQuickFilter(TERM);
      cy.gridReportedRowCount().then((after) => {
        expect(after, 'rows after filtering').to.be.lessThan(before);
        expect(after, 'rows after filtering').to.be.greaterThan(0);
      });
    });
  });

  it('leaves no rows at all when nothing matches', () => {
    cy.requireFeature('quickFilter');
    cy.applyQuickFilter(NO_MATCH);

    cy.gridReportedRowCount().should('eq', 0);
    cy.get(selectors.renderedRows).should('have.length', 0);
  });

  it('restores the whole dataset when the quick filter is cleared', () => {
    cy.requireFeature('quickFilter');

    cy.gridReportedRowCount().then((before) => {
      cy.applyQuickFilter(TERM);
      cy.clearQuickFilter();
      cy.gridReportedRowCount().should('eq', before);
    });
  });

  it('restricts a column filter to its own column', () => {
    cy.requireFeature('columnFilter');
    const colId = columns().secondary;
    const term = 'Brazil';

    cy.applyColumnFilter(colId, term);

    cy.gridColumnValues(colId).then((values) => {
      expect(values.length, 'matching rows').to.be.greaterThan(0);
      values.forEach((value) => {
        expect(value.toLowerCase(), `a visible '${colId}' cell`).to.contain(
          term.toLowerCase()
        );
      });
    });
  });

  it('marks a filtered column with AG Grid active-filter indicator', () => {
    cy.requireFeature('columnFilter');
    const colId = columns().secondary;

    cy.get(selectors.filterActive(colId)).should('not.exist');
    cy.applyColumnFilter(colId, 'Brazil');
    cy.get(selectors.filterActive(colId)).should('exist');
  });

  it('combines filters across two columns, with both conditions holding', () => {
    cy.requireFeature('columnFilter');
    const { secondary, numeric } = columns();

    cy.applyColumnFilter(secondary, 'Brazil');
    cy.gridReportedRowCount().then((afterFirst) => {
      // An "equals" filter on an arbitrary balance may match nothing, which is
      // still a valid conjunction: the assertion below only requires that
      // adding a condition never widens the result.
      cy.applyColumnFilter(numeric, '500000');
      cy.gridReportedRowCount().then((afterBoth) => {
        expect(
          afterBoth,
          'adding a second filter cannot increase the row count'
        ).to.be.at.most(afterFirst);
      });

      cy.get(selectors.filterActive(secondary)).should('exist');
      cy.get(selectors.filterActive(numeric)).should('exist');
    });
  });

  it('matches exactly on a numeric value taken from the grid itself', () => {
    cy.requireFeature('columnFilter');
    const colId = columns().numeric;

    // A column floating filter defaults to the "equals" operator, so filtering
    // by an arbitrary number would match nothing and prove little. Taking a
    // value the grid is already displaying guarantees at least one match and
    // makes the expected outcome exact.
    cy.gridColumnValues(colId).then((values) => {
      const target = parseNumber(values[0]);
      expect(target, `a numeric value parsed from '${values[0]}'`).to.not.eq(null);

      cy.applyColumnFilter(colId, String(target));

      cy.gridColumnValues(colId).then((filtered) => {
        expect(filtered.length, `rows matching ${target}`).to.be.greaterThan(0);
        filtered.forEach((value) => {
          expect(parseNumber(value), `a visible '${colId}' cell`).to.eq(target);
        });
      });
    });
  });
});
