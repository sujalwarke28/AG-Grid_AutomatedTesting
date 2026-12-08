package com.aggrid.qa.configuration;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.Properties;

/**
 * Single source of truth for every externally configurable value.
 *
 * <p>Resolution order for any key, highest precedence first:
 * <ol>
 *   <li>a JVM system property, e.g. {@code -Dbrowser.headless=false}</li>
 *   <li>the properties file for the selected target, e.g. {@code config/remote.properties}</li>
 * </ol>
 *
 * <p>The target itself is chosen with {@code -Dtarget=remote|local} and defaults
 * to {@code remote}, which is the real application under test.
 *
 * <p>Nothing in this class guesses. A key that is absent from both sources is a
 * configuration error and throws, rather than silently falling back to a value
 * a reader of the test would not expect.
 */
public final class Configuration {

    private static final String TARGET_PROPERTY = "target";
    private static final String DEFAULT_TARGET = "remote";

    private static Configuration instance;

    private final String targetName;
    private final Properties properties;

    private Configuration(String targetName, Properties properties) {
        this.targetName = targetName;
        this.properties = properties;
    }

    /** Loads the configuration once per JVM, i.e. once per Maven test run. */
    public static synchronized Configuration get() {
        if (instance == null) {
            String target = resolveTargetName();
            instance = new Configuration(target, loadPropertiesFor(target));
        }
        return instance;
    }

    private static String resolveTargetName() {
        String fromSystem = System.getProperty(TARGET_PROPERTY);
        // Surefire substitutes an unset Maven property as the literal "${target}".
        if (fromSystem == null || fromSystem.isBlank() || fromSystem.startsWith("${")) {
            return DEFAULT_TARGET;
        }
        return fromSystem.trim().toLowerCase();
    }

    /**
     * Finds {@code config/<target>.properties} by walking up from the working
     * directory. This keeps the suite runnable both from the {@code selenium/}
     * module (as Maven does) and from the repository root (as Jenkins may).
     */
    private static Properties loadPropertiesFor(String target) {
        String fileName = target + ".properties";
        Path found = null;

        Path directory = Paths.get("").toAbsolutePath();
        for (int depth = 0; depth < 4 && directory != null; depth++) {
            Path candidate = directory.resolve("config").resolve(fileName);
            if (Files.isRegularFile(candidate)) {
                found = candidate;
                break;
            }
            directory = directory.getParent();
        }

        if (found == null) {
            throw new IllegalStateException(
                    "Could not locate config/" + fileName + " searching upwards from "
                            + Paths.get("").toAbsolutePath()
                            + ". Valid targets are 'remote' and 'local'.");
        }

        Properties loaded = new Properties();
        try (InputStream stream = Files.newInputStream(found)) {
            loaded.load(stream);
        } catch (IOException e) {
            throw new IllegalStateException("Failed to read " + found, e);
        }
        return loaded;
    }

    // ---------------------------------------------------------------- lookups

    /** @throws IllegalStateException when the key is configured nowhere. */
    public String getString(String key) {
        String fromSystem = System.getProperty(key);
        if (fromSystem != null && !fromSystem.isBlank() && !fromSystem.startsWith("${")) {
            return fromSystem.trim();
        }
        String fromFile = properties.getProperty(key);
        if (fromFile == null || fromFile.isBlank()) {
            throw new IllegalStateException(
                    "Missing configuration key '" + key + "' for target '" + targetName + "'.");
        }
        return fromFile.trim();
    }

    public int getInt(String key) {
        String raw = getString(key);
        try {
            return Integer.parseInt(raw);
        } catch (NumberFormatException e) {
            throw new IllegalStateException(
                    "Configuration key '" + key + "' must be an integer but was '" + raw + "'.", e);
        }
    }

    public boolean getBoolean(String key) {
        String raw = getString(key);
        if (!raw.equalsIgnoreCase("true") && !raw.equalsIgnoreCase("false")) {
            throw new IllegalStateException(
                    "Configuration key '" + key + "' must be true or false but was '" + raw + "'.");
        }
        return Boolean.parseBoolean(raw);
    }

    // ------------------------------------------------------- typed accessors

    public String targetName()        { return targetName; }
    public String applicationUrl()    { return getString("target.url"); }
    public String targetDescription() { return getString("target.description"); }

    public String browserName()       { return getString("browser.name"); }
    public boolean headless()         { return getBoolean("browser.headless"); }
    public int windowWidth()          { return getInt("browser.window.width"); }
    public int windowHeight()         { return getInt("browser.window.height"); }

    public Duration explicitWait()    { return Duration.ofSeconds(getInt("wait.explicit.timeout")); }
    public Duration pageLoadTimeout() { return Duration.ofSeconds(getInt("wait.pageload.timeout")); }
    public Duration pollInterval()    { return Duration.ofMillis(getInt("wait.poll.millis")); }

    public int minimumRowCount()      { return getInt("grid.min.row.count"); }
    public int defaultPageSize()      { return getInt("grid.default.page.size"); }

    public Path screenshotDirectory() { return Paths.get(getString("screenshot.directory")); }

    // Column identifiers differ between targets (the live demo nests its game
    // column as "game.name"), so tests ask for a column by role, not by name.
    public String textColumn()      { return getString("grid.column.text"); }
    public String secondaryColumn() { return getString("grid.column.secondary"); }
    public String languageColumn()  { return getString("grid.column.language"); }
    public String numericColumn()   { return getString("grid.column.numeric"); }

    /**
     * Whether the selected target actually exposes a feature.
     *
     * <p>A test for an unsupported feature must be SKIPPED, never failed and
     * never quietly passed. See {@code BaseTest#requireFeature}.
     */
    public boolean supports(String feature) { return getBoolean("feature." + feature); }
}
