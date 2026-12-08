require('./commands');

/**
 * Global behaviour for every spec.
 */

// AG Grid's public demo loads third-party analytics and chart code. An
// exception thrown by that code is not a defect in the grid and must not fail a
// grid test, so unrelated uncaught exceptions are logged and ignored while
// anything originating in the grid itself is left to fail the test.
Cypress.on('uncaught:exception', (error) => {
  const message = String(error && error.message);
  const fromGrid = /ag-?grid/i.test(message) || /ag-?grid/i.test(String(error && error.stack));
  if (fromGrid) {
    return true; // let it fail the test
  }
  /* eslint-disable no-console */
  console.log('[cypress] ignoring an uncaught exception from page code: ' + message);
  return false;
});

before(() => {
  cy.log(`Target: ${Cypress.expose('targetName')} -- ${Cypress.expose('targetDescription')}`);
});
