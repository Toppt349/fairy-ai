package th.fairy.mod;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;

/** The JSON frames shared with Fairy (docs/superpowers/plans/2026-12-07-minecraft-fabric-mod.md). No game classes, so it is testable alone. */
public final class Protocol {
	public static final int VERSION = 1;
	public static final String DEFAULT_URL = "ws://127.0.0.1:38617/fairy";

	private Protocol() {}

	/** Exactly one of token and pairCode is used: a saved token wins. */
	public static String hello(String token, String pairCode, String modVersion, String mcVersion, String serverKind, String player) {
		JsonObject o = new JsonObject();
		o.addProperty("v", VERSION);
		o.addProperty("type", "hello");
		if (token != null && !token.isBlank()) {
			o.addProperty("token", token);
		} else {
			o.addProperty("pair", pairCode);
		}
		o.addProperty("mod_version", modVersion);
		o.addProperty("mc_version", mcVersion);
		o.addProperty("server_kind", serverKind);
		o.addProperty("player", player);
		return o.toString();
	}

	/** The frame as an object, or null when it is not a JSON object with a string "type". */
	public static JsonObject parse(String text) {
		try {
			var tree = JsonParser.parseString(text);
			if (!tree.isJsonObject()) return null;
			JsonObject o = tree.getAsJsonObject();
			var type = o.get("type");
			return type != null && type.isJsonPrimitive() && type.getAsJsonPrimitive().isString() ? o : null;
		} catch (JsonParseException e) {
			return null;
		}
	}

	/** The pairing code is six digits; anything else is not sent anywhere. */
	public static boolean validCode(String code) {
		return code != null && code.matches("[0-9]{6}");
	}

	/** The words the user typed after the prefix ("!f " or "ฟ "), or null when the line is not for Fairy. */
	public static String forFairy(String line) {
		if (line == null) return null;
		for (String prefix : new String[] {"!f ", "ฟ "}) {
			if (line.regionMatches(true, 0, prefix, 0, prefix.length())) {
				String rest = line.substring(prefix.length()).strip();
				return rest.isEmpty() ? null : rest;
			}
		}
		return null;
	}

	public static String chat(String text) {
		JsonObject o = new JsonObject();
		o.addProperty("v", VERSION);
		o.addProperty("type", "chat");
		o.addProperty("text", text);
		return o.toString();
	}

	public static String state(JsonObject data) {
		JsonObject o = new JsonObject();
		o.addProperty("v", VERSION);
		o.addProperty("type", "state");
		o.add("data", data);
		return o.toString();
	}

	/** Always answers a command that had an id: Fairy never takes "sent" for "done". */
	public static String result(String id, boolean ok, String error) {
		JsonObject o = new JsonObject();
		o.addProperty("v", VERSION);
		o.addProperty("type", "result");
		o.addProperty("id", id);
		o.addProperty("ok", ok);
		if (error != null) o.addProperty("error", error);
		return o.toString();
	}

	public static String resultData(String id, JsonObject data) {
		JsonObject o = parse(result(id, true, null));
		o.add("data", data);
		return o.toString();
	}

	/** Only the fields of now that differ from before (null before = everything). */
	public static JsonObject changed(JsonObject now, JsonObject before) {
		JsonObject out = new JsonObject();
		for (var field : now.entrySet()) {
			if (before == null || !field.getValue().equals(before.get(field.getKey()))) out.add(field.getKey(), field.getValue());
		}
		return out;
	}
}
