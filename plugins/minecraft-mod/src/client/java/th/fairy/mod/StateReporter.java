package th.fairy.mod;

import com.google.gson.JsonObject;
import net.minecraft.client.Minecraft;

/** Once a second, tell Fairy what changed about the player. Read-only: it touches nothing in the game. */
final class StateReporter {
	private final Bridge bridge;
	private JsonObject last;
	private boolean wasConnected;
	private int ticks;

	StateReporter(Bridge bridge) {
		this.bridge = bridge;
	}

	/** Call on every client tick. */
	void tick(Minecraft mc) {
		if (++ticks < 20) return;
		ticks = 0;
		boolean connected = bridge.connected();
		if (!connected || mc.player == null || mc.level == null) {
			// A new link must hear everything again
			if (!connected && wasConnected) last = null;
			wasConnected = connected;
			return;
		}
		wasConnected = true;
		var p = mc.player;
		var now = new JsonObject();
		now.addProperty("x", Math.round(p.getX() * 10) / 10.0);
		now.addProperty("y", Math.round(p.getY() * 10) / 10.0);
		now.addProperty("z", Math.round(p.getZ() * 10) / 10.0);
		now.addProperty("yaw", Math.round(p.getYRot()));
		now.addProperty("pitch", Math.round(p.getXRot()));
		now.addProperty("dim", mc.level.dimension().identifier().toString());
		now.addProperty("health", Math.round(p.getHealth() * 10) / 10.0);
		now.addProperty("food", p.getFoodData().getFoodLevel());
		now.addProperty("held", p.getMainHandItem().isEmpty() ? "" : p.getMainHandItem().getHoverName().getString());
		now.addProperty("day_time", Math.floorMod(mc.level.getDefaultClockTime(), (long) World.DAY));
		now.addProperty("raining", mc.level.isRaining());
		now.addProperty("thundering", mc.level.isThundering());
		JsonObject diff = Protocol.changed(now, last);
		if (diff.size() > 0 && bridge.send(Protocol.state(diff))) last = now;
	}
}
