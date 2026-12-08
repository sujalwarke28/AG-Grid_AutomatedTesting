/**
 * Pure helpers for reasoning about displayed cell values.
 *
 * Mirrors the Selenium module's GridValues class, including its handling of
 * accounting notation: AG Grid's public demo formats a negative Bank Balance
 * as `($2,947)`, which means -2947. Stripping the parentheses would turn a
 * correctly sorted sequence into an apparent defect.
 */

function parseNumber(displayed) {
  if (displayed === null || displayed === undefined) {
    return null;
  }
  const trimmed = String(displayed).trim();

  const negative =
    (trimmed.startsWith('(') && trimmed.endsWith(')')) ||
    trimmed.startsWith('-') ||
    trimmed.startsWith('−');

  const digitsOnly = trimmed.replace(/[^0-9.]/g, '');
  if (digitsOnly === '' || digitsOnly === '.') {
    return null;
  }
  const magnitude = Number(digitsOnly);
  if (Number.isNaN(magnitude)) {
    return null;
  }
  return negative ? -magnitude : magnitude;
}

/**
 * Describes the first place a list breaks the expected ordering, or returns
 * null when the list is ordered correctly.
 *
 * Returning a description rather than a boolean is what lets a failure say
 * which adjacent pair of values broke the order.
 */
function firstOrderingBreach(values, ascending) {
  const compare = (a, b) => {
    if (typeof a === 'number' && typeof b === 'number') {
      return a - b;
    }
    return String(a).toLowerCase().localeCompare(String(b).toLowerCase());
  };

  for (let i = 0; i < values.length - 1; i += 1) {
    const current = values[i];
    const next = values[i + 1];
    const comparison = compare(current, next);
    const breached = ascending ? comparison > 0 : comparison < 0;
    if (breached) {
      return `position ${i} -> ${i + 1}: '${current}' then '${next}' breaks ${
        ascending ? 'ascending' : 'descending'
      } order`;
    }
  }
  return null;
}

module.exports = { parseNumber, firstOrderingBreach };
