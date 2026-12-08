const { defineConfig } = require('cypress');

/**
 * Cypress configuration for the AG Grid automation suite.
 *
 * Target selection mirrors the Selenium module, so both suites can be aimed at
 * the same application:
 *
 *   npx cypress run --expose target=local    (default: the local harness)
 *   npx cypress run --expose target=remote   (AG Grid's public demo)
 *
 * Cypress 16 removed `Cypress.env()`. Public, non-secret configuration now
 * travels through the `expose` option and is read in a spec with
 * `Cypress.expose('key')`; `env` is reserved for secrets, of which this
 * project has none. `--env target=...` is still accepted below so an older
 * command line keeps working.
 *
 * The local harness is the default here, unlike Selenium, because Cypress runs
 * inside the page: a third-party site's analytics, service workers and
 * cross-origin requests make it the less reliable of the two environments for
 * an in-page runner, and the harness gives Cypress the full feature set
 * (pagination included) to exercise.
 */

const TARGETS = {
  local: {
    baseUrl: 'http://127.0.0.1:8000',
    path: '/index.html',
    description: 'Local AG Grid Community harness (deterministic, offline)',
    features: {
      pagination: true,
      columnFilter: true,
      quickFilter: true,
      rowSelection: true,
      // Every column of the harness is on screen, so a quick-filter match is
      // always visible in the rendered row.
      allColumnsVisible: true,
    },
    columns: { text: 'name', secondary: 'country', numeric: 'bankBalance' },
    expectedRowCount: 1000,
  },
  remote: {
    baseUrl: 'https://www.ag-grid.com',
    path: '/example/',
    description: 'AG Grid public demo page (live site)',
    // Verified by DOM inspection: the public demo disables pagination and
    // column filters, presenting 1000 rows through virtual scrolling instead.
    features: {
      pagination: false,
      columnFilter: false,
      quickFilter: true,
      rowSelection: true,
      // The demo defines 22 columns and displays only some of them. AG Grid's
      // quick filter searches the row data rather than the rendered cells, so
      // a row can match on a column that is not on screen. Any assertion that
      // the term appears in the visible text would be wrong here.
      allColumnsVisible: false,
    },
    columns: { text: 'name', secondary: 'country', numeric: 'bankBalance' },
    expectedRowCount: 1000,
  },
};

module.exports = defineConfig({
  // Public values readable from a spec with Cypress.expose('key').
  // setupNodeEvents fills the rest in once the target is known.
  expose: {
    target: 'local',
  },

  e2e: {
    specPattern: 'cypress/e2e/**/*.cy.js',
    supportFile: 'cypress/support/e2e.js',
    fixturesFolder: 'cypress/fixtures',

    // Reports land beside the Selenium ones so Jenkins can publish one tree.
    videosFolder: '../reports/cypress/videos',
    screenshotsFolder: '../reports/cypress/screenshots',

    // Video costs disk and time and adds nothing a failure screenshot does not
    // already give on a suite this size. Screenshots on failure stay on.
    video: false,
    screenshotOnRunFailure: true,

    viewportWidth: 1600,
    viewportHeight: 1000,

    // AG Grid's own re-render work, plus a cold page load of the public demo,
    // need more headroom than Cypress' 4s default.
    defaultCommandTimeout: 15000,
    pageLoadTimeout: 60000,
    requestTimeout: 15000,

    retries: { runMode: 0, openMode: 0 },

    // JUnit XML for Jenkins, one file per spec.
    reporter: 'mocha-junit-reporter',
    reporterOptions: {
      mochaFile: '../reports/cypress/junit/cypress-[hash].xml',
      toConsole: false,
      jenkinsMode: true,
      rootSuiteTitle: 'Cypress',
      testsuitesTitle: 'AG Grid Cypress Suite',
    },

    setupNodeEvents(on, config) {
      config.expose = config.expose || {};

      // --expose target=... is the documented route; --env target=... is
      // honoured too so either spelling works on the command line.
      const name = config.expose.target || (config.env && config.env.target) || 'local';
      const target = TARGETS[name];
      if (!target) {
        throw new Error(
          `Unknown target '${name}'. Valid targets: ${Object.keys(TARGETS).join(', ')}`
        );
      }

      config.baseUrl = target.baseUrl;
      Object.assign(config.expose, {
        targetName: name,
        appPath: target.path,
        targetDescription: target.description,
        features: target.features,
        columns: target.columns,
        expectedRowCount: target.expectedRowCount,
      });

      // Printed once per run so a report is never ambiguous about what was tested.
      /* eslint-disable no-console */
      console.log(`\n[cypress] target : ${name} -- ${target.description}`);
      console.log(`[cypress] url    : ${target.baseUrl}${target.path}\n`);

      return config;
    },
  },
});
