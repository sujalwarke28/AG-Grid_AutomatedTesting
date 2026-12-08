package com.aggrid.qa.pages.components;

/**
 * The three sort states AG Grid reports through a header's {@code aria-sort}
 * attribute. Reading the accessibility attribute is more reliable than
 * inspecting which sort icon happens to be visible.
 */
public enum SortState {
    ASCENDING("ascending"),
    DESCENDING("descending"),
    NONE("none");

    private final String ariaValue;

    SortState(String ariaValue) {
        this.ariaValue = ariaValue;
    }

    public String ariaValue() {
        return ariaValue;
    }

    public static SortState fromAria(String value) {
        if (value == null) {
            return NONE;
        }
        for (SortState state : values()) {
            if (state.ariaValue.equalsIgnoreCase(value.trim())) {
                return state;
            }
        }
        return NONE;
    }
}
