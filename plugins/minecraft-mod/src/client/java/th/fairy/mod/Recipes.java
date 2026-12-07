package th.fairy.mod;

import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.display.FurnaceRecipeDisplay;
import net.minecraft.world.item.crafting.display.ShapedCraftingRecipeDisplay;
import net.minecraft.world.item.crafting.display.ShapelessCraftingRecipeDisplay;
import net.minecraft.world.item.crafting.display.SlotDisplay;
import net.minecraft.world.item.crafting.display.SlotDisplayContext;
import net.minecraft.world.item.crafting.display.SmithingRecipeDisplay;
import net.minecraft.world.item.crafting.display.StonecutterRecipeDisplay;

/**
 * "How do I craft this?": finds the game's own recipe (a world this player hosts has them all) and draws it as a crafting
 * table, with the things dropping into their squares one by one.
 */
final class Recipes {
	private static final long SHOWN_MS = 20000;

	/** Which station, best first, when an item can be made at several. */
	private static final List<String> STATIONS = List.of("table", "smithing", "furnace", "stonecutter");

	/** nine squares, row by row (a station other than the table fills the first few); each lists what may go there. */
	private record Sheet(List<List<ItemStack>> grid, ItemStack result, String station) {
		int rank() {
			return STATIONS.indexOf(station);
		}
	}

	private final Bridge bridge;
	private volatile Sheet sheet;
	private volatile long since;
	private int clicked;

	Recipes(Bridge bridge) {
		this.bridge = bridge;
	}

	boolean handle(String type, JsonObject message, String id) {
		if (!type.equals("recipe")) return false;
		var item = message.get("item");
		String wanted = item != null && item.isJsonPrimitive() ? item.getAsString() : "";
		Minecraft.getInstance().execute(() -> find(wanted, id));
		return true;
	}

	private void find(String wanted, String id) {
		var mc = Minecraft.getInstance();
		var server = mc.getSingleplayerServer();
		if (!wanted.matches("[a-z0-9_]{2,60}")) {
			bridge.send(Protocol.result(id, false, "bad_value"));
		} else if (mc.level == null) {
			bridge.send(Protocol.result(id, false, "not_in_world"));
		} else if (server == null) {
			bridge.send(Protocol.result(id, false, "recipes_not_here")); // other people's servers do not share them
		} else {
			var item = BuiltInRegistries.ITEM.getValue(Identifier.withDefaultNamespace(wanted));
			var context = SlotDisplayContext.fromLevel(mc.level);
			Sheet found = null;
			for (var holder : server.getRecipeManager().getRecipes()) {
				for (var display : holder.value().display()) {
					Sheet next = read(display, item, context);
					if (next != null && (found == null || next.rank() < found.rank())) found = next;
				}
				if (found != null && found.rank() == 0) break;
			}
			if (found == null) found = special(wanted);
			if (found == null) {
				bridge.send(Protocol.result(id, false, "no_recipe"));
				return;
			}
			sheet = found;
			since = System.currentTimeMillis();
			clicked = 0;
			Sounds.play(Sounds.OPEN, 1.2f, 0.5f);
			bridge.send(Protocol.resultData(id, describe(found)));
		}
	}

	private static Sheet read(Object display, net.minecraft.world.item.Item item, net.minecraft.util.context.ContextMap context) {
		int width = 3, height = 3;
		List<SlotDisplay> parts;
		SlotDisplay result;
		String station = "table";
		if (display instanceof ShapedCraftingRecipeDisplay shaped) {
			width = shaped.width();
			parts = shaped.ingredients();
			result = shaped.result();
		} else if (display instanceof ShapelessCraftingRecipeDisplay loose) {
			parts = loose.ingredients();
			result = loose.result();
		} else if (display instanceof FurnaceRecipeDisplay oven) {
			parts = List.of(oven.ingredient());
			result = oven.result();
			station = "furnace";
		} else if (display instanceof StonecutterRecipeDisplay cutter) {
			parts = List.of(cutter.input());
			result = cutter.result();
			station = "stonecutter";
		} else if (display instanceof SmithingRecipeDisplay smith) {
			// a trim only decorates what you already have: it is not a way to make the armour
			var template = smith.template().resolveForFirstStack(context);
			if (!template.isEmpty() && BuiltInRegistries.ITEM.getKey(template.getItem()).getPath().endsWith("_armor_trim_smithing_template")) return null;
			parts = List.of(smith.template(), smith.base(), smith.addition());
			result = smith.result();
			station = "smithing";
		} else {
			return null;
		}
		ItemStack made = result.resolveForFirstStack(context);
		if (made.isEmpty() || made.getItem() != item) return null;
		List<List<ItemStack>> grid = new ArrayList<>();
		for (int i = 0; i < 9; i++) grid.add(List.of());
		for (int i = 0; i < parts.size(); i++) {
			int square = i / width * 3 + i % width;
			if (square < 9) grid.set(square, parts.get(i).resolveForStacks(context));
		}
		return new Sheet(grid, made, station);
	}

	/** The few things the game makes by a rule of its own and lists no recipe for. */
	private static Sheet special(String wanted) {
		return switch (wanted) {
			case "firework_rocket" -> shaped(wanted, 3, "paper", "gunpowder");
			case "firework_star" -> shaped(wanted, 1, "gunpowder", "white_dye");
			case "decorated_pot" -> shaped(wanted, 1, "", "brick", "", "brick", "", "brick", "", "brick");
			case "tipped_arrow" -> shaped(wanted, 8, "arrow", "arrow", "arrow", "arrow", "lingering_potion", "arrow", "arrow", "arrow", "arrow");
			default -> null;
		};
	}

	private static Sheet shaped(String made, int count, String... squares) {
		List<List<ItemStack>> grid = new ArrayList<>();
		for (int i = 0; i < 9; i++) grid.add(i < squares.length && !squares[i].isEmpty() ? List.of(stack(squares[i], 1)) : List.of());
		return new Sheet(grid, stack(made, count), "table");
	}

	private static ItemStack stack(String id, int count) {
		return new ItemStack(BuiltInRegistries.ITEM.getValue(Identifier.withDefaultNamespace(id)), count);
	}

	private static JsonObject describe(Sheet s) {
		Map<String, Integer> need = new LinkedHashMap<>();
		for (var choices : s.grid()) {
			if (!choices.isEmpty()) need.merge(BuiltInRegistries.ITEM.getKey(choices.get(0).getItem()).getPath(), 1, Integer::sum);
		}
		JsonObject needs = new JsonObject();
		need.forEach(needs::addProperty);
		JsonObject data = new JsonObject();
		data.add("needs", needs);
		data.addProperty("makes", s.result().getCount());
		data.addProperty("station", s.station());
		return data;
	}

	private static final float SIZE = 0.75f;

	/** Overshoots a little past 1 and settles: the "pop". */
	private static float pop(double t) {
		double u = Math.max(0, Math.min(1, t)) - 1;
		return (float) (1 + 2.7 * u * u * u + 1.7 * u * u);
	}

	void render(GuiGraphicsExtractor g) {
		Sheet s = sheet;
		if (s == null) return;
		long age = System.currentTimeMillis() - since;
		if (age > SHOWN_MS) {
			sheet = null;
			return;
		}
		var font = Minecraft.getInstance().font;
		boolean table = s.station().equals("table");
		int inputs = table ? 9 : s.station().equals("smithing") ? 3 : 1;
		int ax = table ? 62 : 8 + inputs * 18; // where the arrow starts
		int w = ax + 44, h = 62;
		float open = pop(age / 300.0) * (float) Math.min(1.0, (SHOWN_MS - age) / 220.0);
		var pose = g.pose();
		pose.pushMatrix();
		pose.translate(g.guiWidth() - 8 - w * SIZE / 2, g.guiHeight() / 2f);
		pose.scale(SIZE * open, SIZE * open);
		pose.translate(-w / 2f, -h / 2f);
		FairyHud.glass(g, 0, 0, w, h, 9, 1f);
		int placed = 0;
		for (int i = 0; i < inputs; i++) {
			int sx = 4 + (table ? i % 3 : i) * 18, sy = table ? 4 + i / 3 * 18 : 22;
			slot(g, sx, sy);
			var choices = s.grid().get(i);
			if (choices.isEmpty()) continue;
			double t = (age - 260 - placed++ * 130) / 240.0;
			if (t <= 0) continue;
			if (t >= 1 && placed > clicked) {
				clicked = placed;
				Sounds.play(Sounds.SUCK, 1.0f + placed * 0.1f, 0.35f);
			}
			item(g, choices.get((int) (age / 1000 % choices.size())), sx + 9, sy + 9, pop(t));
		}
		// the arrow fills to its very tip as the things go in, then the result pops out
		double fill = Math.max(0, Math.min(1, (age - 260) / (130.0 * placed + 240)));
		int filled = (int) Math.round(17 * (1 - (1 - fill) * (1 - fill)));
		for (int k = 0; k < 17; k++) {
			int half = k < 10 ? 2 : 17 - k;
			g.fill(ax + k, 31 - half, ax + k + 1, 31 + half, k < filled ? 0xFF8FF3FF : 0x55FFFFFF);
		}
		int rx = w - 22, ry = 22;
		slot(g, rx, ry);
		double done = (age - 260 - 130.0 * placed - 240) / 320.0;
		if (done > 0) {
			if (done < 1) { // one soft flash as it appears
				int grow = (int) Math.round(done * 4);
				FairyHud.roundRect(g, rx + 1 - grow, ry + 1 - grow, 16 + grow * 2, 16 + grow * 2, 5, (int) ((1 - done) * 120) << 24 | 0x8FF3FF);
			}
			item(g, s.result(), rx + 9, ry + 9, pop(done));
			if (done >= 1) g.itemDecorations(font, s.result(), rx + 1, ry + 1);
		}
		pose.popMatrix();
	}

	/** An item grown from its own middle. */
	private static void item(GuiGraphicsExtractor g, ItemStack stack, int cx, int cy, float scale) {
		var pose = g.pose();
		pose.pushMatrix();
		pose.translate(cx, cy);
		pose.scale(scale, scale);
		pose.translate(-8, -8);
		g.fakeItem(stack, 0, 0);
		pose.popMatrix();
	}

	/** A square of thinner glass let into the pane. */
	private static void slot(GuiGraphicsExtractor g, int x, int y) {
		FairyHud.roundRect(g, x + 1, y + 1, 16, 16, 4, 0x26FFFFFF);
	}
}
