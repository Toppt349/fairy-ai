package th.fairy.mod;

import java.util.Map;

/** What to type for a time or weather order, and what the world must look like afterwards. No game classes. */
public final class World {
	public static final int DAY = 24000;
	// Where the game's own markers put the clock (checked in the real game, see PROJECT_STATE.md)
	private static final Map<String, Integer> MARKERS = Map.of("day", 1000, "noon", 6000, "night", 13000, "midnight", 18000);
	private static final java.util.Set<String> WEATHER = java.util.Set.of("clear", "rain", "thunder");

	private World() {}

	/** The in-game command for a marker name or a number of ticks, or null when the value is not allowed. */
	public static String timeCommand(String value) {
		if (value == null) return null;
		if (MARKERS.containsKey(value)) return "time set " + value;
		Integer ticks = ticks(value);
		return ticks == null ? null : "time set " + ticks;
	}

	/** The clock reading the command should lead to (mod 24000), or -1. */
	public static int expectedTime(String value) {
		if (value != null && MARKERS.containsKey(value)) return MARKERS.get(value);
		Integer ticks = ticks(value);
		return ticks == null ? -1 : ticks % DAY;
	}

	private static Integer ticks(String value) {
		if (value == null || !value.matches("[0-9]{1,6}")) return null;
		int n = Integer.parseInt(value);
		return n < 0 || n > 10 * DAY ? null : n;
	}

	/** The clock keeps running while we wait, so "near" is enough; midnight wraps around. */
	public static boolean timeNear(long actual, int expected) {
		long gap = Math.floorMod(actual - expected, (long) DAY);
		return gap <= 100 || DAY - gap <= 100;
	}

	public static String weatherCommand(String value) {
		return value != null && WEATHER.contains(value) ? "weather " + value : null;
	}

	public static boolean weatherIs(String value, boolean raining, boolean thundering) {
		return switch (value) {
			case "clear" -> !raining && !thundering;
			case "rain" -> raining && !thundering;
			case "thunder" -> thundering;
			default -> false;
		};
	}
}
