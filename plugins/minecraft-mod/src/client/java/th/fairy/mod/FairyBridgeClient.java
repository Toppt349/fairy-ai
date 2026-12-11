package th.fairy.mod;

import com.mojang.brigadier.arguments.StringArgumentType;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.command.v2.ClientCommandRegistrationCallback;
import net.fabricmc.fabric.api.client.command.v2.ClientCommands;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.message.v1.ClientSendMessageEvents;
import com.mojang.blaze3d.platform.InputConstants;
import net.fabricmc.fabric.api.client.keymapping.v1.KeyMappingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.event.player.UseBlockCallback;
import net.minecraft.client.KeyMapping;
import net.minecraft.world.InteractionResult;
import net.minecraft.client.Minecraft;
import net.minecraft.resources.Identifier;
import net.minecraft.network.chat.Component;

public class FairyBridgeClient implements ClientModInitializer {
	private static final Bridge BRIDGE = new Bridge();
	private static final FairyHud HUD = new FairyHud();
	private static final Actions ACTIONS = new Actions(BRIDGE, HUD, HUD::react);
	private static final Recipes RECIPES = new Recipes(BRIDGE);
	private static final AdminCommands ADMIN = new AdminCommands(BRIDGE, HUD, HUD::react);

	/** Shown only to this player, never sent to a server. Safe from any thread. */
	private static void tell(String text) {
		// What the mod itself says (pairing, connection) is a chat line; what Fairy says is only a short caption by the eye
		if (!text.startsWith("Fairy: ")) {
			HUD.caption(text);
			return;
		}
		HUD.answered(text.substring(7));
		var mc = Minecraft.getInstance();
		mc.execute(() -> {
			if (mc.player != null) mc.player.sendSystemMessage(Component.literal(text));
		});
	}

	/** What the player said to Fairy, from the game chat prefix or from the talk box. */
	private static void ask(String words) {
		if (BRIDGE.send(Protocol.chat(words))) HUD.asked(words);
		else tell("Fairy: not connected, nothing was sent");
	}

	/** A world of your own keeps the memory in its save folder; another person's server, by its address, in config. */
	private static java.nio.file.Path chestFile(Minecraft mc) {
		var server = mc.getSingleplayerServer();
		if (server != null) return server.getWorldPath(net.minecraft.world.level.storage.LevelResource.ROOT).resolve("fairy_chests.json");
		var other = mc.getCurrentServer();
		String name = other == null ? "unknown" : other.ip.replaceAll("[^A-Za-z0-9._-]", "_");
		return net.fabricmc.loader.api.FabricLoader.getInstance().getConfigDir().resolve("fairy_bridge_chests").resolve(name + ".json");
	}

	@Override
	public void onInitializeClient() {
		BRIDGE.onSay(FairyBridgeClient::tell);
		Guard.tellWith(HUD::caption);
		ClientCommandRegistrationCallback.EVENT.register((dispatcher, context) -> dispatcher.register(
			ClientCommands.literal("fairy").then(ClientCommands.literal("pair")
				.then(ClientCommands.argument("code", StringArgumentType.word()).executes(c -> {
					BRIDGE.pair(StringArgumentType.getString(c, "code"));
					return 1;
				})))
				.then(ClientCommands.literal("stop").executes(c -> {
					Minecraft.getInstance().execute(() -> Guard.run("stop", ACTIONS::stopAll));
					return 1;
				}))
				.then(ClientCommands.literal("status").executes(c -> {
					c.getSource().sendFeedback(Component.literal("Fairy: " + (BRIDGE.connected() ? "connected" : "not connected")));
					return 1;
				}))));
		var state = new StateReporter(BRIDGE);
		var world = new WorldCommands(BRIDGE, HUD::react);
		var chests = new ChestScanner(BRIDGE, HUD::react);
		BRIDGE.onCommand((type, message, id) -> world.handle(type, message, id) || chests.handle(type, message, id) || ACTIONS.handle(type, message, id) || ADMIN.handle(type, message, id) || RECIPES.handle(type, message, id));
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("actions", () -> ACTIONS.tick(mc)));
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("admin", () -> ADMIN.tick(mc)));
		var catalog = new Catalog(BRIDGE);
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("catalog", () -> catalog.tick(mc)));
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("chests", () -> chests.tick(mc)));
		UseBlockCallback.EVENT.register((player, level, hand, hit) -> {
			if (level.isClientSide()) Guard.run("chest-use", () -> chests.used(hit.getBlockPos()));
			return InteractionResult.PASS;
		});
		// What was seen in one world says nothing about another
		ClientPlayConnectionEvents.JOIN.register((handler, sender, client) -> Guard.run("chest-memory", () -> chests.memory.open(chestFile(client))));
		ClientPlayConnectionEvents.DISCONNECT.register((handler, client) -> Guard.run("chest-memory", chests.memory::close));
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("state", () -> state.tick(mc)));
		ClientTickEvents.END_CLIENT_TICK.register(mc -> Guard.run("world", () -> world.tick(mc)));
		// A line with the prefix goes to Fairy and never to the server or other players
		ClientSendMessageEvents.ALLOW_CHAT.register(line -> {
			String words = Protocol.forFairy(line);
			if (words == null) return true;
			ask(words);
			return false;
		});
		// The floating eye and its panel, and a key to talk without opening the game chat
		var talk = KeyMappingHelper.registerKeyMapping(new KeyMapping("key.fairy_bridge.talk", InputConstants.KEY_G, KeyMapping.Category.MISC));
		HudElementRegistry.addLast(Identifier.fromNamespaceAndPath("fairy_bridge", "eye"), (g, delta) -> {
			var now = Minecraft.getInstance();
			Guard.run("sort-view", () -> {
				if (ACTIONS.sortingWithoutScreen() && now.player != null) ACTIONS.renderSort(g, g.guiWidth(), g.guiHeight(), now.player.inventoryMenu);
			});
			Guard.run("eye", () -> HUD.render(g, Minecraft.getInstance().gui.screen() instanceof FairyScreen));
			Guard.run("pointer", () -> ACTIONS.render(g));
			Guard.run("recipe-view", () -> RECIPES.render(g));
		});
		ClientTickEvents.END_CLIENT_TICK.register(mc -> {
			Guard.run("talk-key", () -> {
				while (talk.consumeClick()) {
					if (mc.gui.screen() == null && mc.player != null) mc.setScreenAndShow(new FairyScreen(HUD, FairyBridgeClient::ask));
				}
			});
		});
		// While it sorts, the eye and the flying items are drawn over the inventory screen
		net.fabricmc.fabric.api.client.screen.v1.ScreenEvents.AFTER_INIT.register((mc, screen, w, h) -> {
			if (screen instanceof net.minecraft.client.gui.screens.inventory.ContainerScreen chest) {
				net.fabricmc.fabric.api.client.screen.v1.ScreenEvents.afterExtract(screen).register((s, g, mx, my, delta) -> {
					Guard.run("chest-view", () -> {
						if (mc.player != null && mc.player.containerMenu instanceof net.minecraft.world.inventory.ChestMenu menu) ACTIONS.renderChest(g, s, menu);
					});
				});
			}
			if (screen instanceof net.minecraft.client.gui.screens.inventory.InventoryScreen) {
				net.fabricmc.fabric.api.client.screen.v1.ScreenEvents.afterExtract(screen).register((s, g, mx, my, delta) -> {
					Guard.run("sort-view", () -> {
						if (!ACTIONS.sorting() || mc.player == null) return;
						ACTIONS.renderSort(g, s.width, s.height, mc.player.inventoryMenu);
						HUD.render(g, false);
					});
				});
			}
		});
		BRIDGE.start();
	}
}
