package th.fairy.mod;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.inventory.ChestMenu;
import net.minecraft.world.level.block.ChestBlock;
import net.minecraft.world.level.block.entity.BarrelBlockEntity;
import net.minecraft.world.level.block.entity.ChestBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.ChestType;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import th.fairy.mod.ChestMemory.Stack;

/**
 * Finds the chests around the player and reports what is known about them. What is known is only what the player saw when
 * they opened a chest: nothing is opened for them and no chest is read that they never looked into.
 */
final class ChestScanner {
	static final int MAX_RADIUS = 64;
	private static final int MAX_CHESTS = 64;
	private static final int SETTLE_TICKS = 4; // a chest's items arrive from the server a moment after it opens

	final ChestMemory memory = new ChestMemory();
	private final Bridge bridge;
	private final java.util.function.Consumer<String> react;
	private BlockPos lastUsed;
	private int openId = -1;
	private int openTicks;

	ChestScanner(Bridge bridge, java.util.function.Consumer<String> react) {
		this.bridge = bridge;
		this.react = react;
	}

	/** The block the player last used (right click), so an opened chest can be tied to a place. */
	void used(BlockPos pos) {
		lastUsed = pos.immutable();
	}

	private static String dim(Minecraft mc) {
		return mc.level.dimension().identifier().toString();
	}

	private static String id(net.minecraft.world.item.Item item) {
		String id = BuiltInRegistries.ITEM.getKey(item).toString();
		return id.startsWith("minecraft:") ? id.substring(10) : id;
	}

	/** Every client tick: while a chest screen is open, keep what it shows. */
	void tick(Minecraft mc) {
		var player = mc.player;
		if (player == null || mc.level == null) return;
		if (!(player.containerMenu instanceof ChestMenu menu) || lastUsed == null) {
			openId = -1;
			return;
		}
		if (menu.containerId != openId) {
			openId = menu.containerId;
			openTicks = 0;
		}
		if (++openTicks < SETTLE_TICKS) return;
		BlockState state = mc.level.getBlockState(lastUsed);
		if (!(mc.level.getBlockEntity(lastUsed) instanceof ChestBlockEntity) && !(mc.level.getBlockEntity(lastUsed) instanceof BarrelBlockEntity)) return;
		List<Stack> stacks = new ArrayList<>();
		java.util.Map<String, List<Integer>> slots = new java.util.HashMap<>();
		for (int i = 0; i < menu.getRowCount() * 9; i++) {
			var stack = menu.getSlot(i).getItem();
			if (stack.isEmpty()) continue;
			stacks.add(new Stack(id(stack.getItem()), stack.getCount()));
			slots.computeIfAbsent(id(stack.getItem()), k -> new ArrayList<>()).add(i);
		}
		long now = mc.level.getGameTime();
		memory.remember(ChestMemory.key(dim(mc), lastUsed.getX(), lastUsed.getY(), lastUsed.getZ()), stacks, now, slots);
		if (partner(state, lastUsed) != null) {
			BlockPos other = partner(state, lastUsed);
			memory.remember(ChestMemory.key(dim(mc), other.getX(), other.getY(), other.getZ()), stacks, now, slots);
		}
	}

	/** The other half of a double chest, or null. */
	private static BlockPos partner(BlockState state, BlockPos pos) {
		if (state.getBlock() instanceof ChestBlock && state.hasProperty(ChestBlock.TYPE) && state.getValue(ChestBlock.TYPE) != ChestType.SINGLE) {
			return ChestBlock.getConnectedBlockPos(pos, state);
		}
		return null;
	}

	boolean handle(String type, JsonObject message, String id) {
		if (!type.equals("scan_chests")) return false;
		var r = message.get("radius");
		int radius = r != null && r.isJsonPrimitive() && r.getAsJsonPrimitive().isNumber() ? r.getAsInt() : 24;
		Minecraft.getInstance().execute(() -> {
			var mc = Minecraft.getInstance();
			if (radius < 1 || radius > MAX_RADIUS) bridge.send(Protocol.result(id, false, "bad_value"));
			else if (mc.player == null || mc.level == null) bridge.send(Protocol.result(id, false, "not_in_world"));
			else {
				bridge.send(Protocol.resultData(id, scan(mc, radius)));
				react.accept("chest");
			}
		});
		return true;
	}

	private JsonObject scan(Minecraft mc, int radius) {
		var me = mc.player.position();
		String dim = dim(mc);
		long now = mc.level.getGameTime();
		record Found(BlockPos pos, String kind, boolean dbl, double distance) {}
		List<Found> found = new ArrayList<>();
		Set<String> present = new HashSet<>();
		int minX = (int) Math.floor(me.x - radius) >> 4, maxX = (int) Math.floor(me.x + radius) >> 4;
		int minZ = (int) Math.floor(me.z - radius) >> 4, maxZ = (int) Math.floor(me.z + radius) >> 4;
		for (int cx = minX; cx <= maxX; cx++) {
			for (int cz = minZ; cz <= maxZ; cz++) {
				var chunk = mc.level.getChunkSource().getChunk(cx, cz, ChunkStatus.FULL, false);
				if (chunk == null) continue;
				for (var be : chunk.getBlockEntities().values()) {
					if (!(be instanceof ChestBlockEntity) && !(be instanceof BarrelBlockEntity)) continue;
					BlockPos pos = be.getBlockPos();
					double d = Math.sqrt(pos.distToCenterSqr(me));
					if (d > radius) continue;
					BlockState state = be.getBlockState();
					BlockPos other = partner(state, pos);
					present.add(ChestMemory.key(dim, pos.getX(), pos.getY(), pos.getZ()));
					// A double chest is one chest: report it once, from the half that sorts first
					if (other != null && other.asLong() < pos.asLong()) continue;
					found.add(new Found(pos, BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath(), other != null, d));
				}
			}
		}
		// A chest that is gone is forgotten
		for (String key : memory.keys()) {
			if (key.startsWith(dim + "|") && !present.contains(key) && withinLoaded(key, me, radius)) memory.forget(key);
		}
		found.sort((a, b) -> Double.compare(a.distance(), b.distance()));
		JsonArray list = new JsonArray();
		for (Found f : found.subList(0, Math.min(MAX_CHESTS, found.size()))) {
			JsonObject c = new JsonObject();
			c.addProperty("x", f.pos().getX());
			c.addProperty("y", f.pos().getY());
			c.addProperty("z", f.pos().getZ());
			c.addProperty("kind", f.kind());
			c.addProperty("double", f.dbl());
			c.addProperty("distance", Math.round(f.distance() * 10) / 10.0);
			var entry = memory.get(ChestMemory.key(dim, f.pos().getX(), f.pos().getY(), f.pos().getZ()));
			c.addProperty("known", entry != null);
			if (entry != null) {
				c.addProperty("seen_seconds_ago", Math.max(0, (now - entry.seenTick()) / 20));
				JsonArray items = new JsonArray();
				for (Stack s : entry.contents()) {
					JsonObject o = new JsonObject();
					o.addProperty("item", s.item());
					o.addProperty("count", s.count());
					items.add(o);
				}
				c.add("contents", items);
				JsonObject where = new JsonObject();
				entry.slots().forEach((item, places) -> {
					JsonArray a = new JsonArray();
					places.forEach(a::add);
					where.add(item, a);
				});
				c.add("slots", where);
			}
			list.add(c);
		}
		JsonObject data = new JsonObject();
		data.addProperty("radius", radius);
		data.add("chests", list);
		return data;
	}

	/** Only forget chests whose chunk is loaded now; an unloaded chunk says nothing about them. */
	private static boolean withinLoaded(String key, net.minecraft.world.phys.Vec3 me, int radius) {
		String[] p = key.split("\\|");
		try {
			int x = Integer.parseInt(p[1]), z = Integer.parseInt(p[3]);
			var mc = Minecraft.getInstance();
			return Math.hypot(x - me.x, z - me.z) <= radius && mc.level.getChunkSource().getChunk(x >> 4, z >> 4, ChunkStatus.FULL, false) != null;
		} catch (RuntimeException e) {
			return false;
		}
	}
}
