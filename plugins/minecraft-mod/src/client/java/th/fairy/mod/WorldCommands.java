package th.fairy.mod;

import com.google.gson.JsonObject;
import net.minecraft.client.Minecraft;
import net.minecraft.server.permissions.Permissions;

/**
 * time and weather: types the game's own command, then checks the world and answers with what it saw.
 * Needs game-master rights (a world with cheats, or an operator); without them the answer is no_permission.
 */
final class WorldCommands {
	private static final int WAIT_TICKS = 60;
	private static final int WEATHER_WAIT_TICKS = 300; // rain fades in and out over several seconds

	private final Bridge bridge;
	private String pendingId;
	private String pendingKind;
	private String pendingValue;
	private int waited;

	private final java.util.function.Consumer<String> react;

	WorldCommands(Bridge bridge, java.util.function.Consumer<String> react) {
		this.bridge = bridge;
		this.react = react;
	}

	/** Called from the connection thread. */
	boolean handle(String type, JsonObject message, String id) {
		if (!type.equals("set_time") && !type.equals("set_weather")) return false;
		var value = message.get("value");
		String text = value != null && value.isJsonPrimitive() ? value.getAsString() : null;
		Minecraft.getInstance().execute(() -> start(type, text, id));
		return true;
	}

	private void start(String type, String value, String id) {
		var mc = Minecraft.getInstance();
		String command = type.equals("set_time") ? World.timeCommand(value) : World.weatherCommand(value);
		if (command == null) {
			bridge.send(Protocol.result(id, false, "bad_value"));
		} else if (mc.player == null || mc.level == null || mc.getConnection() == null) {
			bridge.send(Protocol.result(id, false, "not_in_world"));
		} else if (!mc.player.permissions().hasPermission(Permissions.COMMANDS_GAMEMASTER)) {
			bridge.send(Protocol.result(id, false, "no_permission"));
		} else if (pendingId != null) {
			bridge.send(Protocol.result(id, false, "busy"));
		} else {
			pendingId = id;
			pendingKind = type;
			pendingValue = value;
			waited = 0;
			mc.getConnection().sendCommand(command);
		}
	}

	/** Every client tick: has the world changed the way the order said? */
	void tick(Minecraft mc) {
		if (pendingId == null) return;
		if (mc.level == null) {
			finish(false, "left_world");
			return;
		}
		boolean done = pendingKind.equals("set_time")
			? World.timeNear(mc.level.getDefaultClockTime(), World.expectedTime(pendingValue))
			: World.weatherIs(pendingValue, mc.level.isRaining(), mc.level.isThundering());
		if (done) finish(true, null);
		else if (++waited >= (pendingKind.equals("set_weather") ? WEATHER_WAIT_TICKS : WAIT_TICKS)) finish(false, "not_changed");
	}

	private void finish(boolean ok, String error) {
		String id = pendingId;
		if (ok) {
			String value = pendingValue;
			react.accept(pendingKind.equals("set_time") ? ("night".equals(value) || "midnight".equals(value) ? "moon" : "sun") : value);
		}
		pendingId = null;
		bridge.send(Protocol.result(id, ok, error));
	}
}
