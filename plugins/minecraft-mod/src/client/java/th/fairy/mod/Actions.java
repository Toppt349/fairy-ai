package th.fairy.mod;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.world.inventory.ContainerInput;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.item.ItemStack;

/**
 * What Fairy can do for the player besides the world clock: point at chests (an arrow and sparkles), walk to one, and sort the
 * inventory one visible click at a time. Walking only runs in a world the player hosts; every action answers with a `result`.
 */
final class Actions {
	private static final int WALK_LIMIT_TICKS = 20 * 60;
	private static final double ARRIVE = 2.4;
	private static final int SORT_CLICK_TICKS = 3;
	private static final int POINT_MS = 12000;

	record Target(double x, double y, double z, String label) {}

	private final Bridge bridge;
	private final FairyHud hud;
	private final Consumer<String> react;
	private volatile List<Target> points = List.of();
	private volatile long pointUntil;
	private volatile String highlight = ""; // the item to light up inside a chest when the player opens it
	private volatile long highlightUntil;

	private String walkId;
	private Target walkTo;
	private int walkTicks, stuckTicks;
	private double lastX, lastZ;

	private String sortId;
	private final List<int[]> clicks = new ArrayList<>();
	private int sortTick;
	private boolean sortOpened;
	private boolean screenless; // creative mode swaps the inventory screen for its own: sort without one and draw the show on the HUD
	private static final int SUCK_TICKS = 16, SPIT_TICKS = 18;
	private long sortAt; // when the current phase began (ms)
	private int phase; // 0 none, 1 items fly into the eye, 2 sorting behind the eye's back, 3 items fly out
	private final ItemStack[] before = new ItemStack[InventoryMenu.INV_SLOT_END];
	private final ItemStack[] after = new ItemStack[InventoryMenu.INV_SLOT_END];

	Actions(Bridge bridge, FairyHud hud, Consumer<String> react) {
		this.bridge = bridge;
		this.hud = hud;
		this.react = react;
	}

	/** Called from the connection thread. */
	boolean handle(String type, JsonObject message, String id) {
		switch (type) {
			case "think" -> {
				var on = message.get("on");
				hud.thinking(on != null && on.isJsonPrimitive() && on.getAsBoolean());
				bridge.send(Protocol.result(id, true, null));
			}
			case "listen" -> {
				var on = message.get("on");
				hud.listening(on != null && on.isJsonPrimitive() && on.getAsBoolean());
				bridge.send(Protocol.result(id, true, null));
			}
			case "point" -> {
				var item = message.get("item");
				highlight = item != null && item.isJsonPrimitive() && item.getAsString().matches("[a-z][a-z_]{1,39}") ? item.getAsString() : "";
				highlightUntil = System.currentTimeMillis() + 90000;
				List<Target> list = targets(message);
				points = list;
				pointUntil = System.currentTimeMillis() + POINT_MS;
				if (!list.isEmpty()) {
					react.accept("chest");
					Minecraft.getInstance().execute(() -> Guard.run("sound", () -> Sounds.play(Sounds.FOUND, 1.2f, 0.8f)));
				}
				bridge.send(Protocol.result(id, true, null));
			}
			case "walk_to" -> {
				List<Target> list = targets(message);
				Guard.later(bridge, id, () -> startWalk(list.isEmpty() ? null : list.get(0), id));
			}
			case "walk_stop" -> Guard.later(bridge, id, () -> {
				stopWalk("stopped");
				stopSort("stopped");
				bridge.send(Protocol.result(id, true, null));
			});
			case "sort_inventory" -> Guard.later(bridge, id, () -> startSort(id));
			default -> {
				return false;
			}
		}
		return true;
	}

	/** The player's own stop: /fairy stop. */
	void stopAll() {
		stopWalk("stopped");
		stopSort("stopped");
		hud.caption("หยุดแล้ว");
	}

	private static List<Target> targets(JsonObject message) {
		List<Target> list = new ArrayList<>();
		var array = message.get("targets");
		if (array == null || !array.isJsonArray()) return list;
		for (var element : array.getAsJsonArray()) {
			if (!element.isJsonObject()) continue;
			JsonObject o = element.getAsJsonObject();
			try {
				String label = o.has("label") ? o.get("label").getAsString() : "";
				list.add(new Target(o.get("x").getAsDouble() + 0.5, o.get("y").getAsDouble(), o.get("z").getAsDouble() + 0.5, label.length() > 24 ? label.substring(0, 24) : label));
			} catch (RuntimeException e) {
				// a target without numbers is skipped
			}
			if (list.size() >= 5) break;
		}
		return list;
	}

	// ---- walking -------------------------------------------------------------------------------------------------

	private void startWalk(Target target, String id) {
		var mc = Minecraft.getInstance();
		if (target == null) bridge.send(Protocol.result(id, false, "bad_value"));
		else if (mc.player == null || mc.level == null) bridge.send(Protocol.result(id, false, "not_in_world"));
		else if (!mc.hasSingleplayerServer()) bridge.send(Protocol.result(id, false, "server_not_allowed")); // other people's servers: never
		else {
			stopWalk("replaced");
			walkId = id;
			walkTo = target;
			walkTicks = stuckTicks = 0;
			lastX = mc.player.getX();
			lastZ = mc.player.getZ();
			hud.caption("กำลังเดินไป " + (target.label().isEmpty() ? "ที่หมาย" : target.label()));
		}
	}

	private void stopWalk(String why) {
		if (walkId == null) return;
		var mc = Minecraft.getInstance();
		mc.options.keyUp.setDown(false);
		mc.options.keyJump.setDown(false);
		boolean arrived = why.equals("arrived");
		bridge.send(Protocol.result(walkId, arrived, arrived ? null : why));
		if (arrived) {
			hud.caption("ถึงแล้ว");
			Sounds.play(Sounds.DONE);
		}
		walkId = null;
		walkTo = null;
	}

	private void walkTick(Minecraft mc) {
		var p = mc.player;
		if (walkId == null || walkTo == null) return;
		// Any screen, damage or the clock stops it: the player is always in charge
		if (p == null || mc.level == null) {
			stopWalk("not_in_world");
			return;
		}
		if (mc.gui.screen() != null) {
			stopWalk("interrupted");
			return;
		}
		if (p.hurtTime > 0) {
			stopWalk("hurt");
			return;
		}
		if (++walkTicks > WALK_LIMIT_TICKS) {
			stopWalk("timeout");
			return;
		}
		double dx = walkTo.x() - p.getX(), dz = walkTo.z() - p.getZ();
		double near = Math.hypot(dx, dz);
		if (near < ARRIVE && Math.abs(walkTo.y() - p.getY()) < 4) {
			stopWalk("arrived");
			return;
		}
		p.setYRot(Moves.steer(p.getYRot(), Moves.yawTo(dx, dz), 18f));
		p.setXRot(Moves.steer(p.getXRot(), 12f, 8f));
		mc.options.keyUp.setDown(true);
		mc.options.keyJump.setDown(p.horizontalCollision && p.onGround() || p.isInWater());
		if (walkTicks % 20 == 0) {
			if (Math.hypot(p.getX() - lastX, p.getZ() - lastZ) < 0.25) stuckTicks++;
			else stuckTicks = 0;
			lastX = p.getX();
			lastZ = p.getZ();
			if (stuckTicks >= 4) stopWalk("blocked");
		}
	}

	// ---- sorting -------------------------------------------------------------------------------------------------

	private void startSort(String id) {
		var mc = Minecraft.getInstance();
		if (mc.player == null || mc.level == null || mc.gameMode == null) {
			bridge.send(Protocol.result(id, false, "not_in_world"));
			return;
		}
		var menu = mc.player.inventoryMenu;
		if (mc.player.containerMenu.containerId != menu.containerId) {
			System.out.println("[FairyBridge] sort refused: menu " + mc.player.containerMenu.getClass().getName() + " id " + mc.player.containerMenu.containerId + " vs " + menu.containerId + ", screen " + mc.gui.screen());
			bridge.send(Protocol.result(id, false, "busy_screen")); // another container (chest, crafting table…) is open
			return;
		}
		if (!menu.getCarried().isEmpty()) {
			// Something is held on the cursor: put it down in an empty backpack slot first, as the player would
			System.out.println("[FairyBridge] sort: cursor holds " + menu.getCarried());
			int empty = -1;
			for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END && empty < 0; s++) {
				if (menu.getSlot(s).getItem().isEmpty()) empty = s;
			}
			if (empty < 0) {
				bridge.send(Protocol.result(id, false, "busy_carried"));
				return;
			}
			click(mc, empty);
		}
		stopSort("replaced");
		List<String> items = new ArrayList<>();
		List<Integer> counts = new ArrayList<>();
		for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END; s++) { // the backpack only, never the hotbar or armour
			var stack = menu.getSlot(s).getItem();
			items.add(stack.isEmpty() ? "" : net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
			counts.add(stack.getCount());
		}
		steps = strays = 0;
		if (Moves.sortSwaps(items, counts).isEmpty() && !hasMergeable(menu)) {
			bridge.send(Protocol.result(id, true, null));
			hud.caption("ของเรียบร้อยอยู่แล้ว");
			return;
		}
		sortId = id;
		sortTick = 0;
		sortOpened = false;
		for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END; s++) before[s] = menu.getSlot(s).getItem().copy();
		phase = 1;
		sortAt = System.currentTimeMillis();
		screenless = mc.player.isCreative();
		if (!screenless) mc.setScreenAndShow(new InventoryScreen(mc.player)); // so the items are seen moving
		hud.caption("กำลังจัดของ…");
		heard = 0;
		Sounds.play(Sounds.OPEN, 1.3f, 0.5f);
	}

	private void stopSort(String why) {
		if (sortId == null) return;
		boolean done = why.equals("done");
		bridge.send(Protocol.result(sortId, done, done ? null : why));
		if (done) {
			hud.caption("จัดของเสร็จแล้ว");
			Sounds.play(Sounds.FINISH, 1.4f, 0.35f);
		}
		sortId = null;
		phase = 0;
		clicks.clear();
	}

	boolean sortingWithoutScreen() {
		return sorting() && screenless;
	}

	boolean sorting() {
		return sortId != null && phase != 0;
	}

	private void sortTick(Minecraft mc) {
		if (sortId == null) return;
		var p = mc.player;
		if (p == null || mc.gameMode == null) {
			stopSort("not_in_world");
			return;
		}
		if (!screenless && !(mc.gui.screen() instanceof InventoryScreen)) {
			if (sortOpened) {
				stopSort("interrupted"); // the player closed it
				return;
			}
			if (++sortTick <= 20) return;
			System.out.println("[FairyBridge] sort: no inventory screen (" + mc.gui.screen() + "), sorting without one");
			screenless = true;
		}
		sortOpened = true;
		var menu = p.inventoryMenu;
		sortTick++;
		long since = System.currentTimeMillis() - sortAt;
		hud.munch(); // the eye chews while it works
		if (phase == 1 || phase == 3) { // a pop for the things going in (rising) and coming out (falling)
			int want = (int) Math.min(8, since / 90);
			if (phase == 3) want += 8;
			if (want > heard) {
				heard = want;
				Sounds.play(Sounds.SUCK, phase == 1 ? 0.8f + want * 0.12f : 2.0f - (want - 8) * 0.12f, 0.45f);
			}
		}
		if (phase == 1) {
			if (since >= SUCK_TICKS * 50L) {
				phase = 2;
				sortAt = System.currentTimeMillis();
			}
			return;
		}
		if (phase == 3) {
			if (since >= SPIT_TICKS * 50L + 300) {
				if (!screenless) mc.setScreenAndShow(null);
				stopSort("done");
			}
			return;
		}
		if (sortTick % 2 != 0) return;
		// Nothing may ever be left on the cursor between two steps: put it in an empty slot, or give up
		if (!menu.getCarried().isEmpty()) {
			int empty = emptySlot(menu);
			if (empty < 0 || ++strays > 3) {
				stopSort("busy_carried");
				return;
			}
			click(mc, empty);
			return;
		}
		if (steps++ > 120 || !nextStep(mc, menu)) {
			for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END; s++) after[s] = menu.getSlot(s).getItem().copy();
			phase = 3;
			sortAt = System.currentTimeMillis();
		}
	}

	private int steps, strays, heard;

	private static boolean hasMergeable(InventoryMenu menu) {
		for (int a = InventoryMenu.INV_SLOT_START; a < InventoryMenu.INV_SLOT_END; a++) {
			var x = menu.getSlot(a).getItem();
			if (x.isEmpty() || x.getCount() >= x.getMaxStackSize()) continue;
			for (int b = a + 1; b < InventoryMenu.INV_SLOT_END; b++) {
				var y = menu.getSlot(b).getItem();
				if (!y.isEmpty() && y.getCount() < y.getMaxStackSize() && ItemStack.isSameItemSameComponents(x, y)) return true;
			}
		}
		return false;
	}

	private static int emptySlot(InventoryMenu menu) {
		for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END; s++) {
			if (menu.getSlot(s).getItem().isEmpty()) return s;
		}
		return -1;
	}

	/** One tidy-up move planned from what the backpack really holds now (so lag or a bad guess can never pile up). False when done. */
	private boolean nextStep(Minecraft mc, InventoryMenu menu) {
		int from = InventoryMenu.INV_SLOT_START, to = InventoryMenu.INV_SLOT_END;
		// 1. Two part-filled stacks of one item become one: pick up the first, put it on the second, put the rest back
		for (int a = from; a < to; a++) {
			var x = menu.getSlot(a).getItem();
			if (x.isEmpty() || x.getCount() >= x.getMaxStackSize()) continue;
			for (int b = a + 1; b < to; b++) {
				var y = menu.getSlot(b).getItem();
				if (y.isEmpty() || y.getCount() >= y.getMaxStackSize() || !ItemStack.isSameItemSameComponents(x, y)) continue;
				click(mc, a);
				click(mc, b);
				click(mc, a);
				return true;
			}
		}
		// 2. Then the first move of the plan that swaps two different items
		List<String> items = new ArrayList<>();
		List<Integer> counts = new ArrayList<>();
		for (int s = from; s < to; s++) {
			var stack = menu.getSlot(s).getItem();
			items.add(stack.isEmpty() ? "" : net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
			counts.add(stack.getCount());
		}
		for (int[] swap : Moves.sortSwaps(items, counts)) {
			if (items.get(swap[0]).equals(items.get(swap[1]))) continue; // equal items would merge, not swap
			int a = from + swap[0], b = from + swap[1];
			click(mc, a);
			click(mc, b);
			click(mc, a);
			return true;
		}
		return false;
	}

	/** Drawn over the inventory screen: the items stream into the eye, and later out of it into their tidy places. */
	void renderSort(GuiGraphicsExtractor g, int screenWidth, int screenHeight, InventoryMenu menu) {
		if (!sorting()) return;
		long since = System.currentTimeMillis() - sortAt;
		int left = (screenWidth - 176) / 2, top = (screenHeight - 166) / 2;
		double ex = hud.eyeX + FairyHud.EYE / 2.0, ey = hud.eyeY + FairyHud.EYE / 2.0;
		var pose = g.pose();
		for (int s = InventoryMenu.INV_SLOT_START; s < InventoryMenu.INV_SLOT_END; s++) {
			var slot = menu.getSlot(s);
			int sx = left + slot.x, sy = top + slot.y;
			int n = s - InventoryMenu.INV_SLOT_START;
			if (phase == 1 || phase == 2) {
				// the real item is hidden behind a slot-coloured square; its copy flies into the eye
				if (!screenless && !before[s].isEmpty()) g.fill(sx, sy, sx + 16, sy + 16, 0xFF8B8B8B);
				if (phase == 1 && !before[s].isEmpty()) {
					double t = Math.min(1.0, Math.max(0.0, (since - n * 12.0) / (SUCK_TICKS * 50.0 - 300)));
					fly(g, pose, before[s], sx, sy, ex, ey, t * t, n);
				}
			} else if (phase == 3 && !after[s].isEmpty()) {
				double t = (since - n * 14.0) / (SPIT_TICKS * 50.0);
				if (t < 1.0) {
					if (!screenless) g.fill(sx, sy, sx + 16, sy + 16, 0xFF8B8B8B);
					if (t > 0) fly(g, pose, after[s], sx, sy, ex, ey, (1.0 - t) * (1.0 - t), n);
				}
			}
		}
	}

	/** One item between its slot (t = 0) and the eye (t = 1), swirling on a spiral with a short glittering tail. */
	private static void fly(GuiGraphicsExtractor g, org.joml.Matrix3x2fStack pose, ItemStack stack, int sx, int sy, double ex, double ey, double t, int n) {
		double vx = sx + 8 - ex, vy = sy + 8 - ey;
		double reach = Math.hypot(vx, vy), from = Math.atan2(vy, vx);
		for (int tail = 3; tail >= 1 && t > 0.02 && t < 0.98; tail--) {
			double u = Math.max(0.0, t - tail * 0.045);
			double a = from + u * u * 4.2, r = reach * (1.0 - u);
			int px = (int) Math.round(ex + Math.cos(a) * r), py = (int) Math.round(ey + Math.sin(a) * r);
			g.fill(px - 1, py - 1, px + 1, py + 1, (150 - tail * 40) << 24 | 0x8FEAFF);
		}
		double a = from + t * t * 4.2, r = reach * (1.0 - t);
		float scale = (float) (1.0 - 0.65 * t * t);
		pose.pushMatrix();
		pose.translate((float) (ex + Math.cos(a) * r), (float) (ey + Math.sin(a) * r));
		pose.scale(scale, scale);
		pose.rotate((float) (t * 5.0));
		pose.translate(-8, -8);
		g.fakeItem(stack, 0, 0);
		pose.popMatrix();
		if (t > 0.9) { // a little flash where it goes in or comes out
			int glow = (int) ((t - 0.9) * 10 * 140) << 24;
			int s = 3 + n % 3;
			g.fill((int) ex - s, (int) ey, (int) ex + s + 1, (int) ey + 1, glow | 0xDFFBFF);
			g.fill((int) ex, (int) ey - s, (int) ex + 1, (int) ey + s + 1, glow | 0xDFFBFF);
		}
	}

	private static void click(Minecraft mc, int slot) {
		mc.gameMode.handleContainerInput(mc.player.inventoryMenu.containerId, slot, 0, ContainerInput.PICKUP, mc.player);
	}

	// ---- tick and draw -------------------------------------------------------------------------------------------

	void tick(Minecraft mc) {
		walkTick(mc);
		sortTick(mc);
		markerTick(mc);
	}

	private final List<Marker> markers = new ArrayList<>();
	private List<Target> marked = List.of();

	/** Keeps one spinning 3D item over each pointed-at chest, and takes them away when the time is up or the world changes. */
	private void markerTick(Minecraft mc) {
		boolean show = mc.level != null && System.currentTimeMillis() <= pointUntil;
		List<Target> want = show ? points : List.of();
		boolean stale = !markers.isEmpty() && markers.get(0).level() != mc.level;
		if (want == marked && !stale) return;
		for (Marker m : markers) {
			if (m.level() instanceof net.minecraft.client.multiplayer.ClientLevel level) level.removeEntity(m.getId(), net.minecraft.world.entity.Entity.RemovalReason.DISCARDED);
		}
		markers.clear();
		marked = want;
		if (want.isEmpty()) return;
		var item = highlight.isEmpty() ? net.minecraft.world.item.Items.CHEST
			: net.minecraft.core.registries.BuiltInRegistries.ITEM.getValue(net.minecraft.resources.Identifier.withDefaultNamespace(highlight));
		int n = 0;
		for (Target t : want) {
			Marker m = new Marker(mc.level, t.x(), t.y() + 2.5, t.z(), new ItemStack(item), -7700 - n++);
			mc.level.addEntity(m);
			markers.add(m);
		}
	}

	/** Over an open chest: a pulsing frame on every slot that holds the item Fairy was asked to find. */
	void renderChest(GuiGraphicsExtractor g, net.minecraft.client.gui.screens.Screen screen, net.minecraft.world.inventory.ChestMenu menu) {
		if (highlight.isEmpty() || System.currentTimeMillis() > highlightUntil) return;
		int left = (screen.width - 176) / 2, top = (screen.height - (114 + menu.getRowCount() * 18)) / 2;
		int pulse = (int) (140 + 115 * Math.sin(System.currentTimeMillis() / 140.0));
		for (int i = 0; i < menu.getRowCount() * 9; i++) {
			var stack = menu.getSlot(i).getItem();
			if (stack.isEmpty() || !net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).getPath().equals(highlight)) continue;
			var slot = menu.getSlot(i);
			int x = left + slot.x, y = top + slot.y, c = pulse << 24 | 0x7FFFD4;
			FairyHud.roundRect(g, x - 1, y - 1, 18, 18, 4, pulse / 5 << 24 | 0xDFFBFF); // thin enough to see the item through
			g.fill(x + 2, y - 1, x + 14, y, c);
			g.fill(x + 2, y + 16, x + 14, y + 17, c);
			g.fill(x - 1, y + 2, x, y + 14, c);
			g.fill(x + 16, y + 2, x + 17, y + 14, c);
		}
	}

	/** An arrow around the crosshair toward each pointed-at chest, with the distance. */
	void render(GuiGraphicsExtractor g) {
		var mc = Minecraft.getInstance();
		long now = System.currentTimeMillis();
		var p = mc.player;
		if (p == null || now > pointUntil || points.isEmpty()) return;
		float fade = (float) Math.min(1.0, (pointUntil - now) / 800.0);
		int cx = g.guiWidth() / 2, cy = g.guiHeight() / 2;
		var eyes = p.getEyePosition();
		int n = 0;
		for (Target t : points) {
			double dx = t.x() - eyes.x, dz = t.z() - eyes.z;
			float rel = Moves.turn(p.getYRot(), Moves.yawTo(dx, dz));
			double ang = Math.toRadians(rel);
			if (n == 0) hud.lookToward((float) Math.sin(ang), (float) -Math.cos(ang));
			double beat = (now % 900) / 900.0; // one bounce: quick in, easing back
			float bob = (float) (Math.sin(beat * Math.PI) * 4);
			float size = n == 0 ? 1f : 0.7f;
			float alpha = fade * (n == 0 ? 1f : 0.7f);
			float[] spot = Moves.project(dx, t.y() + 1.35 - eyes.y, dz, p.getYRot(), p.getXRot(), mc.options.fov().get(), g.guiWidth(), g.guiHeight());
			float lx, ly;
			if (spot != null && spot[0] > 24 && spot[0] < g.guiWidth() - 24 && spot[1] > 40 && spot[1] < g.guiHeight() - 50) {
				// the chest is in view: the arrow bounces above it, pointing down into it
				pointer(g, spot[0], spot[1] - 9 - bob, (float) Math.PI, size, alpha);
				pointer(g, spot[0], spot[1] - 17 - bob * 0.5f, (float) Math.PI, size * 0.65f, alpha * (float) (0.25 + 0.3 * Math.sin(beat * Math.PI)));
				lx = spot[0];
				ly = spot[1] - 31;
			} else { // out of view: it circles the crosshair and shows the way to turn
				float r = 30 + bob;
				pointer(g, cx + (float) Math.sin(ang) * r, cy - (float) Math.cos(ang) * r, (float) ang, size, alpha);
				pointer(g, cx + (float) Math.sin(ang) * (r - 8), cy - (float) Math.cos(ang) * (r - 8), (float) ang, size * 0.65f, alpha * 0.35f);
				lx = cx + (float) Math.sin(ang) * 50;
				ly = cy - (float) Math.cos(ang) * 50;
			}
			if (n == 0) { // only the nearest gets words
				var label = FairyHud.thai((t.label().isEmpty() ? "" : t.label() + " ") + Math.round(Math.hypot(dx, dz)) + " ม.");
				int w = mc.font.width(label) + 12;
				var pose = g.pose();
				pose.pushMatrix();
				pose.translate(lx, ly);
				pose.scale(0.75f, 0.75f);
				FairyHud.glass(g, -w / 2, -7, w, 14, 6, fade);
				g.centeredText(mc.font, label, 0, -4, Math.max(4, Math.round(fade * 255)) << 24 | 0xEFF8FF);
				pose.popMatrix();
			}
			n++;
		}
	}

	private static net.minecraft.resources.Identifier arrowTexture;

	/** The pointer picture, centred at (x, y) and turned; it is drawn once by the mod itself. */
	private static void pointer(GuiGraphicsExtractor g, float x, float y, float turn, float size, float alpha) {
		int n = Moves.ARROW;
		if (arrowTexture == null) {
			var image = new com.mojang.blaze3d.platform.NativeImage(n, n, false);
			for (int py = 0; py < n; py++) {
				for (int px = 0; px < n; px++) image.setPixel(px, py, Moves.arrowPixel(px, py));
			}
			arrowTexture = net.minecraft.resources.Identifier.fromNamespaceAndPath("fairy_bridge", "pointer");
			Minecraft.getInstance().getTextureManager().register(arrowTexture, new net.minecraft.client.renderer.texture.DynamicTexture(() -> "fairy pointer", image));
		}
		var pose = g.pose();
		pose.pushMatrix();
		pose.translate(x, y);
		pose.rotate(turn);
		pose.scale(size, size);
		pose.translate(-8, -8);
		g.blit(net.minecraft.client.renderer.RenderPipelines.GUI_TEXTURED, arrowTexture, 0, 0, 0f, 0f, 16, 16, n, n, n, n, Math.round(alpha * 255) << 24 | 0xFFFFFF);
		pose.popMatrix();
	}
}
