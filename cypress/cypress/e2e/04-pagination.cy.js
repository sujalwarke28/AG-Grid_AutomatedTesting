const selectors = require('../support/selectors');

/**
 * Pagination.
 *
 * Skipped on the remote target: AG Grid's public demo renders its pagination
 * panel with the `ag-hidden` class and presents 1000 rows through virtual
 * scrolling instead. The skip is reported with its reason rather than being
 * recorded as a pass or a failure.
 */
describe('AG Grid pagination', () => {
  beforeEach(() => {
    cy.openGrid();
  });

  it('shows a pagination panel summarising the whole dataset', () => {
    cy.requireFeature('pagination');

    cy.get(selectors.pagingPanel).should('be.visible').and('not.have.class', 'ag-hidden');
    cy.get(selectors.pagingRowCount)
      .invoke('text')
      .then((text) => {
        const total = Number(text.replace(/[^0-9]/g, ''));
        expect(total, 'the dataset size the panel reports').to.eq(
          Cypress.expose('expectedRowCount')
        );
      });
    cy.get(selectors.pagingCurrent).should('have.value', '1');
    cy.get(selectors.pagingFirstRow).should('have.text', '1');
  });

  it('disables the backward controls on the first page', () => {
    cy.requireFeature('pagination');

    cy.get(selectors.pagingFirst).should('have.class', 'ag-disabled');
    cy.get(selectors.pagingPrevious).should('have.class', 'ag-disabled');
    cy.get(selectors.pagingNext).should('not.have.class', 'ag-disabled');
  });

  it('advances the row window when moving to the next page', () => {
    cy.requireFeature('pagination');

    cy.get(selectors.pagingLastRow)
      .invoke('text')
      .then((lastRowBefore) => {
        const boundary = Number(lastRowBefore.replace(/[^0-9]/g, ''));

        cy.gridColumnValues(Cypress.expose('columns').text).then((valuesBefore) => {
          cy.goToNextPage();

          cy.get(selectors.pagingFirstRow)
            .invoke('text')
            .then((firstRowAfter) => {
              expect(
                Number(firstRowAfter.replace(/[^0-9]/g, '')),
                'the next page should begin on the row after the previous page ended'
              ).to.eq(boundary + 1);
            });

          cy.gridColumnValues(Cypress.expose('columns').text).then((valuesAfter) => {
            expect(
              valuesAfter,
              'the displayed rows should actually change between pages'
            ).to.not.deep.eq(valuesBefore);
          });
        });
      });
  });

  it('returns to the same first page when paging back', () => {
    cy.requireFeature('pagination');

    cy.gridColumnValues(Cypress.expose('columns').text).then((pageOne) => {
      cy.goToNextPage();
      cy.goToPreviousPage();
      cy.get(selectors.pagingCurrent).should('have.value', '1');
      cy.gridColumnValues(Cypress.expose('columns').text).should('deep.eq', pageOne);
    });
  });

  it('reaches the end of the dataset on the last page', () => {
    cy.requireFeature('pagination');

    cy.get(selectors.pagingLast).click();
    cy.get(selectors.pagingNext).should('have.class', 'ag-disabled');
    cy.get(selectors.pagingLast).should('have.class', 'ag-disabled');
    cy.get(selectors.pagingLastRow)
      .invoke('text')
      .then((text) => {
        expect(
          Number(text.replace(/[^0-9]/g, '')),
          'the last page should end on the final row'
        ).to.eq(Cypress.expose('expectedRowCount'));
      });
  });

  it('changes how many rows a page holds when the page size changes', () => {
    cy.requireFeature('pagination');

    cy.get(selectors.pageSizePicker).click();
    cy.get(selectors.selectListItems).should('have.length.greaterThan', 1);

    // Picks the smallest offered size, which is guaranteed to differ from the
    // default of 100 and makes the resulting row count easy to assert.
    cy.get(selectors.selectListItems).then(($items) => {
      const sizes = [];
      $items.each((_, item) => sizes.push(Number(item.innerText.replace(/[^0-9]/g, ''))));
      const smallest = Math.min(...sizes.filter((n) => n > 0));

      cy.get(selectors.selectListItems).contains(String(smallest)).click();
      cy.get(selectors.pageSizeDisplay).should('contain.text', String(smallest));
      cy.get(selectors.pagingLastRow).should('have.text', String(smallest));
    });
  });
});
