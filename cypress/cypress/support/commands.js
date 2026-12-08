/// <reference types="cypress" />
const selectors = require('./selectors');
const { parseNumber, firstOrderingBreach } = require('./values');

/**
 * Custom commands that encapsulate AG Grid's behaviour.
 *
 * The point of these is the same as the Page Object Model on the Selenium side:
 * a spec should read as the behaviour it checks, and the knowledge of how AG
 * Grid's DOM works should live in exactly one place.
 *
 * No `cy.wait(<number>)` appears anywhere in this suite. Cypress' assertions
 * retry on their own, so every synchronisation point here is an assertion about
 * the state the grid should have reached.
 */

// ---------------------------------------------------------------- navigation

Cypress.Commands.add('openGrid', () => {
  cy.visit(Cypress.expose('appPath'));

  cy.get(selectors.gridRoot, { timeout: 60000 }).should('be.visible');
  cy.get(selectors.loadingOverlay).should('not.exist');
  cy.get(selectors.headerCells).should('have.length.greaterThan', 0);
  cy.get(selectors.renderedRows).should('have.length.greaterThan', 0);
});

/**
 * Returns the grid to a known state. Uses the harness controls when present,
 * and otherwise reloads, so no test can inherit another's filters or sort.
 */
Cypress.Commands.add('resetGrid', () => {
  cy.document().then((doc) => {
    if (doc.querySelector(selectors.harnessClearFilters)) {
      cy.get(selectors.harnessClearFilters).click();
      cy.get(selectors.harnessClearSort).click();
      cy.get(selectors.harnessDeselectAll).click();
      cy.get(selectors.selectedRows).should('have.length', 0);

      if (doc.querySelector(selectors.pagingPanel)) {
        cy.get('body').then(() => {
          cy.get(selectors.pagingFirst).then(($first) => {
            if (!$first.hasClass('ag-disabled')) {
              cy.wrap($first).click();
              cy.get(selectors.pagingCurrent).should('have.value', '1');
            }
          });
        });
      }
    } else {
      cy.openGrid();
    }
  });
});

// -------------------------------------------------------------------- reading

/**
 * Displayed values of a column, for the rows currently rendered, in order.
 *
 * Reads through `cy.get('body')` rather than asserting on the rows directly,
 * so that a legitimately empty grid yields `[]` instead of failing. A filter
 * that matches nothing is a valid state this suite needs to inspect.
 */
Cypress.Commands.add('gridColumnValues', (colId) =>
  cy.get('body').then(($body) => {
    const $rows = $body.find(selectors.renderedRows);
    const byIndex = [];
    $rows.each((_, row) => {
      const index = Number(row.getAttribute('row-index'));
      const cell = row.querySelector(`div.ag-cell[col-id="${colId}"]`);
      if (cell) {
        byIndex.push({ index, text: cell.innerText.replace(/ /g, ' ').trim() });
      }
    });
    return byIndex.sort((a, b) => a.index - b.index).map((entry) => entry.text);
  })
);

/**
 * The number of data rows the grid reports, read from `aria-rowcount` with the
 * rendered header rows subtracted. A floating-filter row makes that offset two
 * rather than one, so it is counted rather than assumed.
 */
Cypress.Commands.add('gridReportedRowCount', () =>
  cy.get(`${selectors.gridRoot} [aria-rowcount]`).then(($grid) => {
    const total = Number($grid.attr('aria-rowcount'));
    return cy.get(selectors.headerRow).then(($headers) =>
      total - Math.max($headers.length, 1)
    );
  })
);

Cypress.Commands.add('gridRenderedRowCount', () =>
  cy.get('body').then(($body) => $body.find(selectors.renderedRows).length)
);

/**
 * Asserts a column is ordered, retrying until the grid agrees or the command
 * times out.
 *
 * This is the sound way to check a sort in Cypress. `cy.get(...).should(cb)`
 * re-runs both the query and the callback, so the assertion keeps re-reading
 * the live DOM until the grid has finished re-rendering. Reading the values
 * once and checking them afterwards cannot do that: AG Grid publishes a
 * header's new `aria-sort` before the rows have been repainted, so a single
 * read can catch the previous order and report a defect that does not exist.
 */
Cypress.Commands.add('assertColumnOrdered', (colId, ascending) => {
  cy.get(selectors.renderedRows).should(($rows) => {
    const entries = [];
    $rows.each((_, row) => {
      const cell = row.querySelector(`div.ag-cell[col-id="${colId}"]`);
      if (cell) {
        entries.push({
          index: Number(row.getAttribute('row-index')),
          text: cell.innerText.replace(/\u00a0/g, ' ').trim(),
        });
      }
    });
    entries.sort((a, b) => a.index - b.index);
    const values = entries.map((e) => e.text);

    expect(values.length, 'rendered rows to judge the order by').to.be.at.least(5);

    const numeric = values.every((v) => parseNumber(v) !== null);
    const comparable = numeric ? values.map(parseNumber) : values;

    const breach = firstOrderingBreach(comparable, ascending);
    expect(
      breach,
      `${ascending ? 'ascending' : 'descending'} order of '${colId}'`
    ).to.eq(null);
  });
});

/**
 * Re-reads a column until two consecutive reads agree, then yields the values.
 *
 * AG Grid publishes a header's new `aria-sort` before it has finished
 * re-rendering the row viewport. Reading immediately after the attribute
 * changes can therefore catch a half-updated screen and report an ordering
 * defect that does not exist. Each retry goes back through the Cypress command
 * queue, which spaces the reads.
 */
Cypress.Commands.add('gridColumnValuesSettled', (colId, attempts = 15) => {
  const read = (remaining) =>
    cy.gridColumnValues(colId).then((first) =>
      cy.gridColumnValues(colId).then((second) => {
        if (JSON.stringify(first) === JSON.stringify(second)) {
          return second;
        }
        if (remaining === 0) {
          throw new Error(
            `Column '${colId}' never stopped changing; the grid is still re-rendering.`
          );
        }
        return read(remaining - 1);
      })
    );
  return read(attempts);
});

// ------------------------------------------------------------------- sorting

/** Clicks a column header once and waits for its aria-sort to change. */
Cypress.Commands.add('clickColumnHeader', (colId) => {
  cy.get(selectors.headerCell(colId))
    .invoke('attr', 'aria-sort')
    .then((before) => {
      cy.get(selectors.headerClickTarget(colId)).click();
      cy.get(selectors.headerCell(colId))
        .should('not.have.attr', 'aria-sort', before || 'none');
    });
});

/**
 * Sorts a column into a specific state.
 *
 * AG Grid cycles ascending, descending, then unsorted, so the loop below needs
 * at most three clicks from any starting point. Each step asserts the new state
 * before the next click, which is what keeps it synchronised.
 */
Cypress.Commands.add('sortColumn', (colId, desired) => {
  const step = (remaining) => {
    cy.get(selectors.headerCell(colId))
      .invoke('attr', 'aria-sort')
      .then((state) => {
        if ((state || 'none') === desired) {
          return;
        }
        if (remaining === 0) {
          throw new Error(
            `Could not sort column '${colId}' into '${desired}'; it is '${state}'.`
          );
        }
        cy.clickColumnHeader(colId);
        step(remaining - 1);
      });
  };
  step(3);
  cy.get(selectors.headerCell(colId)).should('have.attr', 'aria-sort', desired);
});

// ----------------------------------------------------------------- filtering

/**
 * Types into the quick filter and waits for the reported row count to stop
 * changing. AG Grid debounces filter input, so the wait is on the count
 * holding steady across retries rather than on a fixed delay.
 */
/**
 * Types into the quick filter and waits for the grid to report a different
 * number of rows.
 *
 * The wait is on an observable change, not on the count merely holding still.
 * AG Grid's public demo debounces its quick filter by roughly two and a half
 * seconds on a 1000-row dataset; a "has it stopped changing?" check passes
 * immediately during that window, because the count has not started changing
 * yet. `cy.get(...).should('not.have.attr', ...)` retries properly and waits
 * for the real outcome.
 */
Cypress.Commands.add('applyQuickFilter', (text) => {
  cy.gridAriaRowCount().then((before) => {
    // Typed one key at a time rather than with `{ delay: 0 }`: the demo's
    // quick filter is a React controlled input, and a single-tick paste left
    // the text in the DOM without React ever seeing it.
    cy.get(selectors.quickFilter).first().clear().type(text);
    cy.get(`${selectors.gridRoot} [aria-rowcount]`)
      .should('not.have.attr', 'aria-rowcount', before);
  });
});

Cypress.Commands.add('clearQuickFilter', () => {
  cy.gridAriaRowCount().then((before) => {
    cy.get(selectors.quickFilter).first().clear();
    cy.get(`${selectors.gridRoot} [aria-rowcount]`)
      .should('not.have.attr', 'aria-rowcount', before);
  });
});

/** The raw aria-rowcount attribute, used as the grid's "has anything changed" signal. */
Cypress.Commands.add('gridAriaRowCount', () =>
  cy.get(`${selectors.gridRoot} [aria-rowcount]`).invoke('attr', 'aria-rowcount')
);

Cypress.Commands.add('applyColumnFilter', (colId, text) => {
  cy.gridAriaRowCount().then((before) => {
    cy.get(selectors.floatingFilterInput(colId)).clear().type(text);
    // AG Grid's own confirmation that it accepted the filter, followed by the
    // row count actually moving.
    cy.get(selectors.filterActive(colId)).should('exist');
    cy.get(`${selectors.gridRoot} [aria-rowcount]`)
      .should('not.have.attr', 'aria-rowcount', before);
  });
});

/**
 * Waits until the reported row count is the same on two consecutive reads.
 *
 * Cypress' `should` retries with a gap between attempts, so the two reads are
 * genuinely spaced and a 500ms filter debounce cannot slip between them.
 */
Cypress.Commands.add('waitForRowCountToSettle', () => {
  cy.gridReportedRowCount().then((first) => {
    cy.gridReportedRowCount().should('eq', first);
  });
});

// ----------------------------------------------------------------- selection

Cypress.Commands.add('selectGridRow', (rowIndex) => {
  cy.get(selectors.rowCheckbox(rowIndex)).click();
  cy.get(selectors.row(rowIndex)).should('have.attr', 'aria-selected', 'true');
});

Cypress.Commands.add('deselectGridRow', (rowIndex) => {
  cy.get(selectors.rowCheckbox(rowIndex)).click();
  cy.get(selectors.row(rowIndex)).should('have.attr', 'aria-selected', 'false');
});

// ---------------------------------------------------------------- pagination

Cypress.Commands.add('currentPage', () =>
  cy.get(selectors.pagingCurrent).invoke('val').then((value) => Number(value))
);

Cypress.Commands.add('goToNextPage', () => {
  cy.currentPage().then((before) => {
    cy.get(selectors.pagingNext).should('not.have.class', 'ag-disabled').click();
    cy.get(selectors.pagingCurrent).should('have.value', String(before + 1));
  });
});

Cypress.Commands.add('goToPreviousPage', () => {
  cy.currentPage().then((before) => {
    cy.get(selectors.pagingPrevious).should('not.have.class', 'ag-disabled').click();
    cy.get(selectors.pagingCurrent).should('have.value', String(before - 1));
  });
});

// ------------------------------------------------------------- feature gating

/**
 * Skips the current test when the configured target does not support a
 * feature, with the reason in the report. Matches the Selenium module's
 * behaviour: an unsupported feature is "not verified here", never a failure
 * and never a silent pass.
 */
Cypress.Commands.add('requireFeature', function (feature) {
  const features = Cypress.expose('features') || {};
  if (!features[feature]) {
    cy.log(
      `NOT VERIFIED on target '${Cypress.expose('targetName')}': ` +
        `this target does not provide '${feature}'.`
    );
    this.skip();
  }
});
