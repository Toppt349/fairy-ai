package th.fairy.mod;

import java.util.Set;

/**
 * The admin commands Fairy may run. The mod builds every command itself from this fixed list; text from Fairy or its model is
 * never typed into the game. Nothing here deletes: no clear, kill, setblock, fill, op, ban or stop.
 */
public final class Admin {
	private Admin() {}

	private static final Set<String> MODES = Set.of("survival", "creative", "adventure", "spectator");
	private static final Set<String> DIFFICULTY = Set.of("peaceful", "easy", "normal", "hard");
	private static final Set<String> EFFECTS = Set.of("night_vision", "speed", "jump_boost", "water_breathing", "fire_resistance");
	private static final Set<String> RULES = Set.of("keep_inventory", "advance_time", "advance_weather", "mob_griefing", "spawn_monsters");

	/** The command (without the slash), or null when the request is not on the list. */
	public static String command(String kind, String value) {
		if (kind == null || value == null) return null;
		if (kind.equals("gamemode")) return MODES.contains(value) ? "gamemode " + value : null;
		if (kind.equals("difficulty")) return DIFFICULTY.contains(value) ? "difficulty " + value : null;
		if (kind.equals("effect")) {
			if (value.equals("heal")) return "effect give @s minecraft:instant_health 1 10";
			if (value.equals("feed")) return "effect give @s minecraft:saturation 1 10";
			if (value.equals("clear")) return "effect clear @s";
			return EFFECTS.contains(value) ? "effect give @s minecraft:" + value + " 600" : null;
		}
		if (kind.equals("give")) {
			if (!value.matches("[a-z][a-z_]{1,39} [1-9][0-9]{0,2}")) return null;
			String[] p = value.split(" ");
			return Integer.parseInt(p[1]) <= 640 ? "give @s minecraft:" + p[0] + " " + p[1] : null;
		}
		if (kind.equals("xp")) {
			if (!value.matches("[1-9][0-9]{0,2}")) return null;
			return Integer.parseInt(value) <= 100 ? "experience add @s " + value + " levels" : null;
		}
		if (kind.equals("teleport")) {
			if (!value.matches("-?[0-9]{1,8} -?[0-9]{1,3} -?[0-9]{1,8}")) return null;
			String[] p = value.split(" ");
			int x = Integer.parseInt(p[0]), y = Integer.parseInt(p[1]), z = Integer.parseInt(p[2]);
			return Math.abs(x) < 29_999_000 && Math.abs(z) < 29_999_000 && y >= -64 && y <= 400 ? "tp @s " + x + " " + y + " " + z : null;
		}
		if (kind.equals("spawnpoint")) return value.equals("here") ? "spawnpoint @s" : null;
		if (RULES.contains(kind)) {
			if (value.equals("on")) return "gamerule " + kind + " true";
			return value.equals("off") ? "gamerule " + kind + " false" : null;
		}
		return null;
	}
}
