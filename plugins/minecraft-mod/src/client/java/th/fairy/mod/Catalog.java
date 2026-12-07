package th.fairy.mod;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.nio.charset.StandardCharsets;
import net.minecraft.client.Minecraft;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;

/** Tells Fairy every item this game has, with the game's own English and Thai names, once per connection. */
final class Catalog {
	private final Bridge bridge;
	private boolean sent;

	Catalog(Bridge bridge) {
		this.bridge = bridge;
	}

	void tick(Minecraft mc) {
		if (!bridge.connected()) {
			sent = false;
			return;
		}
		if (sent) return;
		sent = true;
		JsonObject english = names(mc, "en_us"), thai = names(mc, "th_th");
		JsonObject items = new JsonObject();
		for (var item : BuiltInRegistries.ITEM) {
			var id = BuiltInRegistries.ITEM.getKey(item);
			if (!id.getNamespace().equals("minecraft")) continue;
			String key = item.getDescriptionId();
			JsonArray both = new JsonArray();
			both.add(english.has(key) ? english.get(key).getAsString() : id.getPath().replace('_', ' '));
			both.add(thai.has(key) ? thai.get(key).getAsString() : "");
			items.add(id.getPath(), both);
		}
		JsonObject message = new JsonObject();
		message.addProperty("v", Protocol.VERSION);
		message.addProperty("type", "catalog");
		message.add("items", items);
		sent = bridge.send(message.toString());
	}

	private static JsonObject names(Minecraft mc, String language) {
		JsonObject all = new JsonObject();
		for (var resource : mc.getResourceManager().getResourceStack(Identifier.withDefaultNamespace("lang/" + language + ".json"))) {
			try (var reader = new java.io.InputStreamReader(resource.open(), StandardCharsets.UTF_8)) {
				JsonParser.parseReader(reader).getAsJsonObject().entrySet().forEach(e -> all.add(e.getKey(), e.getValue()));
			} catch (Exception e) {
				System.out.println("[FairyBridge] could not read " + language + " names: " + e);
			}
		}
		System.out.println("[FairyBridge] " + language + " names: " + all.size());
		return all;
	}
}
