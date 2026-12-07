package th.fairy.mod;

import com.google.gson.JsonObject;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.permissions.Permissions;
import net.minecraft.world.effect.MobEffects;

/** Runs one command from {@link Admin}'s list and answers with what the game shows afterwards, or says it could not check. */
final class AdminCommands {
	private static final int WAIT_TICKS = 60;

	private final Bridge bridge;
	private final FairyHud hud;
	private final Consumer<String> react;
	private String id;
	private BooleanSupplier check;
	private int waited;

	AdminCommands(Bridge bridge, FairyHud hud, Consumer<String> react) {
		this.bridge = bridge;
		this.hud = hud;
		this.react = react;
	}

	boolean handle(String type, JsonObject message, String ident) {
		if (!type.equals("admin")) return false;
		String kind = text(message, "kind"), value = text(message, "value");
		Minecraft.getInstance().execute(() -> start(kind, value, ident));
		return true;
	}

	private static String text(JsonObject o, String key) {
		var v = o.get(key);
		return v != null && v.isJsonPrimitive() ? v.getAsString() : null;
	}

	private void start(String kind, String value, String ident) {
		var mc = Minecraft.getInstance();
		if ("kill_monsters".equals(kind)) {
			killMonsters(mc, ident);
			return;
		}
		String command = Admin.command(kind, value);
		if (command == null) bridge.send(Protocol.result(ident, false, "bad_value"));
		else if (mc.player == null || mc.level == null || mc.getConnection() == null || mc.gameMode == null) bridge.send(Protocol.result(ident, false, "not_in_world"));
		else if (!mc.player.permissions().hasPermission(Permissions.COMMANDS_GAMEMASTER)) bridge.send(Protocol.result(ident, false, "no_permission"));
		else if (id != null) bridge.send(Protocol.result(ident, false, "busy"));
		else {
			check = checkFor(mc, kind, value);
			id = ident;
			waited = 0;
			mc.getConnection().sendCommand(command);
		}
	}

	/** Monsters within 16 blocks, one by one and by their own id: never players, animals, villagers or pets. */
	private void killMonsters(Minecraft mc, String ident) {
		if (mc.player == null || mc.level == null || mc.getConnection() == null) bridge.send(Protocol.result(ident, false, "not_in_world"));
		else if (!mc.player.permissions().hasPermission(Permissions.COMMANDS_GAMEMASTER)) bridge.send(Protocol.result(ident, false, "no_permission"));
		else if (id != null) bridge.send(Protocol.result(ident, false, "busy"));
		else {
			var found = mc.level.getEntitiesOfClass(net.minecraft.world.entity.LivingEntity.class, mc.player.getBoundingBox().inflate(16),
				e -> e instanceof net.minecraft.world.entity.monster.Enemy && e.isAlive());
			if (found.isEmpty()) {
				bridge.send(Protocol.result(ident, false, "no_monsters"));
				return;
			}
			var chosen = found.stream().limit(30).toList();
			for (var monster : chosen) mc.getConnection().sendCommand("kill " + monster.getStringUUID());
			check = () -> chosen.stream().noneMatch(net.minecraft.world.entity.LivingEntity::isAlive);
			id = ident;
			waited = 0;
		}
	}

	/** What must be true afterwards, or null when the client cannot see it. */
	private static BooleanSupplier checkFor(Minecraft mc, String kind, String value) {
		var p = mc.player;
		switch (kind) {
			case "gamemode":
				return () -> mc.gameMode.getPlayerMode().name().equalsIgnoreCase(value);
			case "difficulty":
				return () -> mc.level.getDifficulty().name().equalsIgnoreCase(value);
			case "give": {
				String item = value.split(" ")[0];
				int before = count(mc, item);
				return () -> count(mc, item) > before;
			}
			case "xp": {
				int before = p.experienceLevel;
				return () -> mc.player.experienceLevel > before;
			}
			case "teleport": {
				String[] to = value.split(" ");
				return () -> mc.player.position().distanceTo(new net.minecraft.world.phys.Vec3(Integer.parseInt(to[0]) + 0.5, Integer.parseInt(to[1]), Integer.parseInt(to[2]) + 0.5)) < 3;
			}
			case "effect": {
				var effect = switch (value) {
					case "night_vision" -> MobEffects.NIGHT_VISION;
					case "speed" -> MobEffects.SPEED;
					case "jump_boost" -> MobEffects.JUMP_BOOST;
					case "water_breathing" -> MobEffects.WATER_BREATHING;
					case "fire_resistance" -> MobEffects.FIRE_RESISTANCE;
					default -> null;
				};
				return effect == null ? null : () -> mc.player.hasEffect(effect);
			}
			default:
				return null;
		}
	}

	private static int count(Minecraft mc, String item) {
		int total = 0;
		var inventory = mc.player.getInventory();
		for (int i = 0; i < inventory.getContainerSize(); i++) {
			var stack = inventory.getItem(i);
			if (!stack.isEmpty() && BuiltInRegistries.ITEM.getKey(stack.getItem()).getPath().equals(item)) total += stack.getCount();
		}
		return total;
	}

	void tick(Minecraft mc) {
		if (id == null) return;
		if (mc.player == null || mc.level == null) {
			done(false, false, "left_world");
		} else if (check == null) {
			if (++waited >= 10) done(true, false, null);
		} else if (check.getAsBoolean()) {
			done(true, true, null);
		} else if (++waited > WAIT_TICKS) {
			done(false, false, "not_changed");
		}
	}

	private void done(boolean ok, boolean verified, String error) {
		if (ok) {
			JsonObject data = new JsonObject();
			data.addProperty("verified", verified);
			bridge.send(Protocol.resultData(id, data));
			react.accept("clear");
			Sounds.play(Sounds.DONE);
			hud.caption("ทำให้แล้ว");
		} else {
			bridge.send(Protocol.result(id, false, error));
		}
		id = null;
		check = null;
	}
}
