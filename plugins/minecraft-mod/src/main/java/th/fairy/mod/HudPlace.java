package th.fairy.mod;

import com.google.gson.JsonObject;

/** Where the eye sits, as fractions of the free screen area so it keeps its place at any window size or GUI scale. */
public record HudPlace(float fx, float fy) {
	public static final HudPlace DEFAULT = new HudPlace(0.5f, 0.09f);

	public HudPlace {
		fx = clamp(fx);
		fy = clamp(fy);
	}

	private static float clamp(float v) {
		return Float.isNaN(v) ? 0.5f : Math.max(0f, Math.min(1f, v));
	}

	/** In the lower part of the screen the talk panel grows upward so it never runs off the bottom. */
	public boolean panelBelow() {
		return fy < 0.55f;
	}

	public String toJson() {
		JsonObject o = new JsonObject();
		o.addProperty("fx", fx);
		o.addProperty("fy", fy);
		return o.toString();
	}

	/** The saved place, or the default for anything unreadable. */
	public static HudPlace fromJson(String text) {
		try {
			var o = com.google.gson.JsonParser.parseString(text).getAsJsonObject();
			return new HudPlace(o.get("fx").getAsFloat(), o.get("fy").getAsFloat());
		} catch (RuntimeException e) {
			return DEFAULT;
		}
	}
}
