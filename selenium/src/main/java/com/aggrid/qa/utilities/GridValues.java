package com.aggrid.qa.utilities;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Pure helpers for reasoning about the values read out of the grid.
 *
 * <p>Kept free of WebDriver on purpose: sort-order verification is ordinary
 * logic, and keeping it separate means it is easy to read, easy to reason
 * about, and the assertion messages can be precise about which pair of
 * adjacent values broke the expected ordering.
 */
public final class GridValues {

    private GridValues() {
    }

    /**
     * Parses a displayed cell value into a number, tolerating the currency
     * symbols, thousands separators and whitespace AG Grid value formatters
     * introduce. Returns {@code null} when the text holds no digits.
     *
     * <h3>Accounting notation</h3>
     * A value wrapped in parentheses is negative. AG Grid's public demo
     * formats its Bank Balance column this way, so {@code ($2,947)} means
     * -2947, not 2947.
     *
     * <p>This matters more than it looks. The first version of this method
     * stripped every non-digit character, which turned the correctly sorted
     * sequence -2947, -2526, -2365 into 2947, 2526, 2365 and made the
     * ascending-sort test report a defect in AG Grid that did not exist. The
     * lesson is recorded here because it is the exact trap the project is
     * supposed to avoid: a verification helper that misreads the application
     * manufactures false failures.
     */
    public static Double parseNumber(String displayed) {
        if (displayed == null) {
            return null;
        }
        String trimmed = displayed.trim();

        // Accounting notation, and an explicit leading minus, both mean negative.
        boolean negative = (trimmed.startsWith("(") && trimmed.endsWith(")"))
                || trimmed.startsWith("-")
                || trimmed.startsWith("\u2212");  // Unicode minus sign

        String digitsOnly = trimmed.replaceAll("[^0-9.]", "");
        if (digitsOnly.isBlank() || digitsOnly.equals(".")) {
            return null;
        }
        try {
            double magnitude = Double.parseDouble(digitsOnly);
            return negative ? -magnitude : magnitude;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    public static List<Double> parseNumbers(List<String> displayed) {
        List<Double> numbers = new ArrayList<>(displayed.size());
        for (String value : displayed) {
            Double parsed = parseNumber(value);
            if (parsed != null) {
                numbers.add(parsed);
            }
        }
        return numbers;
    }

    /**
     * Describes the first place a list breaks the expected ordering, or returns
     * {@code null} when the list is correctly ordered.
     *
     * <p>Returning a description rather than a boolean is what lets a failing
     * assertion say <em>"position 7: 'Zara Silva' then 'Aarav Costa'"</em>
     * instead of merely <em>"expected true but found false"</em>.
     */
    public static <T> String firstOrderingBreach(List<T> values,
                                                 Comparator<? super T> comparator,
                                                 boolean ascending) {
        for (int i = 0; i < values.size() - 1; i++) {
            T current = values.get(i);
            T next = values.get(i + 1);
            int comparison = comparator.compare(current, next);
            boolean breached = ascending ? comparison > 0 : comparison < 0;
            if (breached) {
                return "position " + i + " -> " + (i + 1) + ": '" + current + "' then '" + next
                        + "' breaks " + (ascending ? "ascending" : "descending") + " order";
            }
        }
        return null;
    }

    /** Case-insensitive ordering check for text columns. */
    public static String firstTextOrderingBreach(List<String> values, boolean ascending) {
        return firstOrderingBreach(values, String.CASE_INSENSITIVE_ORDER, ascending);
    }

    public static String firstNumericOrderingBreach(List<Double> values, boolean ascending) {
        return firstOrderingBreach(values, Comparator.naturalOrder(), ascending);
    }

    /** Renders a short preview of a list for assertion messages. */
    public static String preview(List<?> values, int limit) {
        int shown = Math.min(limit, values.size());
        StringBuilder builder = new StringBuilder("[");
        for (int i = 0; i < shown; i++) {
            if (i > 0) {
                builder.append(", ");
            }
            builder.append(values.get(i));
        }
        if (values.size() > shown) {
            builder.append(", ... (").append(values.size()).append(" total)");
        }
        return builder.append(']').toString();
    }
}
