package th.fairy.mod;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.NativeImage;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.util.FormattedCharSequence;

/**
 * The floating eye and its talk panel, drawn on the game screen. The eye pictures are the user's own artwork, exported by Fairy
 * into its data folder; nothing of it is stored in this mod.
 */
final class FairyHud {
	private static final String[] LAYERS = {"outer", "iris", "pupil", "glint", "glow"};
	static final int EYE = 26;
	private static final int PANEL_WIDTH = 132;
	private static final int LINE = 10;
	private static final int MAX_LINES = 3;
	private static final long THINK_LIMIT_MS = 45000;
	private static final long SPEAK_MS = 2500;

	/** Minecraft's own font draws Thai tone marks out of place, so Fairy's text uses the mod's Thai font (IBM Plex Sans Thai, OFL). */
	static final net.minecraft.network.chat.Style THAI = net.minecraft.network.chat.Style.EMPTY.withFont(
		new net.minecraft.network.chat.FontDescription.Resource(Identifier.fromNamespaceAndPath("fairy_bridge", "thai")));

	/** Said beside the eye when a part of the mod has been switched off; % is the part. */
	static final String THAI_PROBLEM = "ส่วน % มีปัญหา ปิดไว้ก่อนจนกว่าจะเปิดเกมใหม่";

	static Component thai(String text) {
		return Component.literal(text).withStyle(THAI);
	}

	final ChatLog log = new ChatLog();
	/** Where the input box goes: just beyond the panel, on the side the panel grows toward. */
	volatile int inputY = 4 + EYE;
	/** The eye as last drawn, for picking it up with the mouse. */
	volatile int eyeX, eyeY;
	volatile HudPlace place = loadPlace();
	/** While the talk screen is open the eye looks at the pointer and can be dragged. */
	volatile boolean following, grabbed, hovered;
	volatile double mouseX, mouseY;
	private volatile long droppedAt = -100000;
	private float followX, followY;
	private volatile String reaction = "";
	private volatile long reactionAt = -100000;
	private static final long REACT_MS = 3000;

	/** A little pixel picture beside the eye after Fairy changes the world: sun, moon, rain, thunder or sparkles. */
	void react(String kind) {
		reaction = kind;
		reactionAt = System.currentTimeMillis();
	}
	private final Identifier[] ids = new Identifier[LAYERS.length];
	private int textureSize = 160;
	private boolean loaded;
	private long retryAt;
	private volatile long thinkingSince = -1;
	private volatile long speakingUntil = -1;

	private static final Path PLACE_FILE = FabricLoader.getInstance().getConfigDir().resolve("fairy_bridge_hud.json");

	private static HudPlace loadPlace() {
		try {
			return HudPlace.fromJson(Files.readString(PLACE_FILE));
		} catch (java.io.IOException e) {
			return HudPlace.DEFAULT;
		}
	}

	void savePlace() {
		try {
			Files.writeString(PLACE_FILE, place.toJson());
		} catch (java.io.IOException e) {
			System.out.println("[FairyBridge] could not save the eye's place: " + e);
		}
	}

	boolean overEye(double x, double y) {
		return x >= eyeX - 10 && x <= eyeX + EYE + 10 && y >= eyeY - 10 && y <= eyeY + EYE + 10;
	}

	/** Put the eye's centre under the pointer (the grab point is kept by the caller). */
	void moveTo(double centreX, double centreY, int width, int height) {
		place = new HudPlace((float) ((centreX - EYE / 2.0) / (width - EYE)), (float) ((centreY - EYE / 2.0) / (height - EYE)));
	}

	void dropped() {
		droppedAt = System.currentTimeMillis();
		savePlace();
	}

	/** The user said something: Fairy is now thinking until it answers. */
	void asked(String text) {
		long now = System.currentTimeMillis();
		log.add(text, true, now);
		thinkingSince = now;
	}

	/** The thing Fairy is doing, in a few words, beside the eye; it fades after a while. */
	void caption(String text) {
		captionText = text;
		captionAt = System.currentTimeMillis();
	}

	private volatile long munchUntil;
	private final Drift drift = new Drift();
	private long steppedAt;
	private float lastYaw, lastPitch;
	private volatile long lookUntil;
	private volatile float lookX, lookY;

	/** Turn the eye toward something (a unit direction on the screen) for a moment. */
	void lookToward(float x, float y) {
		lookX = x;
		lookY = y;
		lookUntil = System.currentTimeMillis() + 150;
	}

	/** The eye swells and shrinks quickly, as if chewing: used while it sorts the inventory. */
	void munch() {
		munchUntil = System.currentTimeMillis() + 250;
	}

	private volatile long listeningSince = -1;

	/** The user is speaking to Fairy: rings of sound travel into the eye until it stops listening. */
	void listening(boolean on) {
		listeningSince = on ? System.currentTimeMillis() : -1;
	}

	private void ears(GuiGraphicsExtractor g, int ex, int ey, long now) {
		long since = listeningSince;
		if (since < 0 || now - since > 60000) return;
		double fadeIn = Math.min(1.0, (now - since) / 300.0);
		int cx = ex + EYE / 2, cy = ey + EYE / 2;
		for (int wave = 0; wave < 3; wave++) {
			double f = 1.0 - ((now / 900.0 + wave / 3.0) % 1.0); // travelling inwards: it is taking the sound in
			double r = EYE * 0.55 + f * 11;
			int a = (int) (fadeIn * (1.0 - f) * 220) << 24;
			for (int side = -1; side <= 1; side += 2) {
				for (int k = -5; k <= 5; k++) {
					double angle = k * 0.14;
					int x = cx + (int) Math.round(side * Math.cos(angle) * r), y = cy + (int) Math.round(Math.sin(angle) * r);
					g.fill(x, y, x + 1, y + 1, a | 0x9FF3FF);
				}
			}
		}
		for (int bar = -3; bar <= 3; bar++) { // a little voice meter under it
			int h = 1 + (int) Math.round(3 * Math.abs(Math.sin(now / 130.0 + bar * 1.3)) * (1.0 - Math.abs(bar) / 5.0));
			g.fill(cx + bar * 3 - 1, ey + EYE + 5 - h / 2, cx + bar * 3 + 1, ey + EYE + 5 + (h + 1) / 2, (int) (fadeIn * 220) << 24 | 0x7FD8FF);
		}
	}

	void thinking(boolean on) {
		thinkingSince = on ? System.currentTimeMillis() : -1;
	}

	private volatile String captionText = "";
	private volatile long captionAt = -100000;
	private static final long CAPTION_MS = 5000;

	private void captionLine(GuiGraphicsExtractor g, Minecraft mc, int width, int ex, int ey, long now) {
		long age = now - captionAt;
		if (age < 0 || age > CAPTION_MS || captionText.isEmpty()) return;
		float a = (float) Math.min(1.0, Math.min(age / 250.0, (CAPTION_MS - age) / 600.0));
		var lines = mc.font.split(thai(captionText), 170);
		int count = Math.min(3, lines.size());
		int w = 12;
		for (int i = 0; i < count; i++) w = Math.max(w, mc.font.width(lines.get(i)) + 12);
		int h = count * 10 + 3;
		float size = 0.65f;
		float x = Math.max(2, Math.min(width - w * size - 2, ex + EYE / 2 - w * size / 2));
		float y = place.panelBelow() ? ey + EYE + 7 : ey - h * size - 3;
		var pose = g.pose();
		pose.pushMatrix();
		pose.translate(x, y + (1f - a) * 4); // rises into place
		pose.scale(size, size);
		glass(g, 0, 0, w, h, 6, a);
		for (int i = 0; i < count; i++) g.text(mc.font, lines.get(i), 6, 2 + i * 10, Math.max(4, Math.round(a * 255)) << 24 | 0xEFF8FF, true);
		pose.popMatrix();
	}

	/** Tiny stars that circle the eye; three round dots while it thinks. */
	private void twinkles(GuiGraphicsExtractor g, int ex, int ey, long now, boolean busy) {
		double t = now / 1000.0;
		int n = busy ? 3 : 2;
		for (int i = 0; i < n; i++) {
			double ang = t * (busy ? 2.4 : 0.8) + i * 2 * Math.PI / n;
			double r = EYE * 0.62 + (busy ? 0 : 2 * Math.sin(t * 1.3 + i));
			int x = ex + EYE / 2 + (int) Math.round(Math.cos(ang) * r);
			int y = ey + EYE / 2 + (int) Math.round(Math.sin(ang) * r);
			int a = (int) (60 + 150 * Math.abs(Math.sin(t * 2.1 + i * 1.9))) << 24;
			g.fill(x, y, x + 1, y + 1, (a >>> 1 & 0xFF000000) | 0x7FD8FF);
		}
	}

	void answered(String text) {
		long now = System.currentTimeMillis();
		log.add(text, false, now);
		thinkingSince = -1;
		speakingUntil = now + SPEAK_MS;
	}

	private EyePose.State state(long now) {
		if (thinkingSince >= 0 && now - thinkingSince < THINK_LIMIT_MS) return EyePose.State.THINKING;
		return now < speakingUntil ? EyePose.State.SPEAKING : EyePose.State.IDLE;
	}

	private void load(Minecraft mc, long now) {
		if (loaded || now < retryAt) return;
		retryAt = now + 5000; // Fairy writes the pictures when it starts; look again every few seconds
		Path folder = FabricLoader.getInstance().isDevelopmentEnvironment() || true
			? Path.of(System.getenv().getOrDefault("LOCALAPPDATA", "."), "Fairy AI", "minecraft-mod", "eye")
			: null;
		try {
			for (String name : LAYERS) {
				if (!Files.exists(folder.resolve(name + ".png"))) return;
			}
			Path measures = folder.resolve("eye.json");
			if (Files.exists(measures)) {
				JsonObject o = Protocol.parse("{\"type\":\"m\"," + Files.readString(measures).strip().substring(1));
				if (o != null && o.has("size")) textureSize = o.get("size").getAsInt();
			}
			for (int i = 0; i < LAYERS.length; i++) {
				NativeImage image;
				try (var in = Files.newInputStream(folder.resolve(LAYERS[i] + ".png"))) {
					image = NativeImage.read(in);
				}
				String name = LAYERS[i];
				ids[i] = Identifier.fromNamespaceAndPath("fairy_bridge", "eye/" + name);
				mc.getTextureManager().register(ids[i], new DynamicTexture(() -> "fairy eye " + name, image));
			}
			loaded = true;
		} catch (Exception e) {
			System.out.println("[FairyBridge] eye pictures not loaded: " + e);
		}
	}

	void render(GuiGraphicsExtractor g, boolean inputOpen) {
		var mc = Minecraft.getInstance();
		long now = System.currentTimeMillis();
		load(mc, now);
		int width = g.guiWidth();
		int height = g.guiHeight();
		var at = place;
		int ex = Math.round(at.fx() * (width - EYE));
		int ey = Math.round(at.fy() * (height - EYE));
		eyeX = ex;
		eyeY = ey;
		hovered = inputOpen && overEye(mouseX, mouseY);
		inputY = at.panelBelow() ? ey + EYE + 4 : ey - 22;
		boolean busy = thinkingSince >= 0 || now < speakingUntil;
		float ox = 0f, oy = 0f;
		var player = mc.player;
		float dt = (now - steppedAt) / 1000f;
		if (player != null) {
			float yaw = Moves.turn(lastYaw, player.getYRot()), pitch = player.getXRot() - lastPitch;
			if (dt > 0.001f) { // the HUD may be drawn twice in a frame (over the inventory): step only once
				drift.step(now / 1000.0, dt, dt > 0.5f ? 0f : yaw, dt > 0.5f ? 0f : pitch);
				lastYaw = player.getYRot();
				lastPitch = player.getXRot();
				steppedAt = now;
			}
		}
		if (!grabbed && !inputOpen) {
			ox = drift.x();
			oy = drift.y();
		}
		// Keep it on the screen, and remember where it really is for picking it up
		ox = Math.max(-ex, Math.min(width - EYE - ex, ox));
		oy = Math.max(-ey, Math.min(height - EYE - ey, oy));
		eyeX = ex + Math.round(ox);
		eyeY = ey + Math.round(oy);
		var pose = g.pose();
		pose.pushMatrix();
		pose.translate(ox, oy); // sub-pixel, so the float is smooth
		ears(g, ex, ey, now);
		if (busy) twinkles(g, ex, ey, now, true);
		if (loaded) {
			pose.pushMatrix();
			pose.translate(ex + EYE / 2f, ey + EYE / 2f);
			pose.rotate(grabbed ? 0f : drift.tilt());
			float breathe = (float) Math.sin(now / 900.0) * 0.025f;
			pose.scale(1f + breathe, 1f - breathe);
			pose.translate(-ex - EYE / 2f, -ey - EYE / 2f);
			eye(g, ex, ey, EyePose.at(now, state(now)), now);
			pose.popMatrix();
		}
		sprites(g, ex, ey, width, now);
		captionLine(g, mc, width, ex, ey, now);
		pose.popMatrix();
	}

	private static final String[] SUN = {".###.", "#####", "#####", "#####", ".###."};
	private static final String[] MOON = {".###.", "##...", "##...", "##...", ".###."};
	private static final String[] CLOUD = {"...##.....", ".#####.##.", "##########", ".########."};
	private static final String[] CHEST = {"########", "########", "########", "########", "########"};
	private static final String[] SPARK = {"..#..", "..#..", "#####", "..#..", "..#.."};

	private static void sprite(GuiGraphicsExtractor g, String[] rows, int x, int y, int colour) {
		for (int r = 0; r < rows.length; r++) {
			for (int c = 0; c < rows[r].length(); c++) {
				if (rows[r].charAt(c) == '#') g.fill(x + c, y + r, x + c + 1, y + r + 1, colour);
			}
		}
	}

	/** The reaction picture, in Minecraft's own pixel style, fading out at the end. */
	private void sprites(GuiGraphicsExtractor g, int ex, int ey, int width, long now) {
		long age = now - reactionAt;
		if (age < 0 || age > REACT_MS || reaction.isEmpty()) return;
		int a = (int) (255 * Math.min(1.0, (REACT_MS - age) / 600.0)) << 24;
		int x = ex + EYE + 4;
		if (x + 14 > width) x = ex - 16;
		int y = ey + 2;
		double t = age / 1000.0;
		switch (reaction) {
			case "sun" -> {
				sprite(g, SUN, x + 3, y + 3, a | 0xFFD84A);
				for (int i = 0; i < 8; i++) {
					double ang = t * 1.5 + i * Math.PI / 4;
					g.fill(x + 5 + (int) Math.round(5.5 * Math.cos(ang)), y + 5 + (int) Math.round(5.5 * Math.sin(ang)), x + 6 + (int) Math.round(5.5 * Math.cos(ang)), y + 6 + (int) Math.round(5.5 * Math.sin(ang)), a | 0xFFF0A0);
				}
			}
			case "moon" -> {
				sprite(g, MOON, x + 2, y + 3, a | 0xE8EEFF);
				int tw = (int) (Math.abs(Math.sin(t * 4)) * 255) << 24;
				g.fill(x + 10, y + 1, x + 11, y + 2, Math.min(a, tw) | 0xFFFFFF);
				g.fill(x + 9, y + 9, x + 10, y + 10, Math.min(a, (int) (Math.abs(Math.cos(t * 4)) * 255) << 24) | 0xFFFFFF);
			}
			case "rain", "thunder" -> {
				boolean storm = reaction.equals("thunder");
				sprite(g, CLOUD, x, y, a | (storm ? 0x8A93A6 : 0xDDE6F2));
				for (int i = 0; i < 5; i++) {
					int fall = (int) ((t * 14 + i * 5) % 9);
					g.fill(x + 1 + i * 2, y + 5 + fall, x + 2 + i * 2, y + 7 + fall, a | 0x6FB8FF);
				}
				if (storm && ((int) (t * 6) % 3 == 0)) {
					g.fill(x + 4, y + 4, x + 6, y + 6, a | 0xFFE85A);
					g.fill(x + 3, y + 6, x + 5, y + 8, a | 0xFFE85A);
					g.fill(x + 4, y + 8, x + 5, y + 11, a | 0xFFE85A);
				}
			}
			case "chest" -> {
				// a search ping: rings spread from the eye
				for (int i = 0; i < 3; i++) {
					double ring = (t * 0.9 + i / 3.0) % 1.0;
					int r = (int) (EYE * 0.6 + ring * EYE * 1.3);
					int ra = (int) ((1.0 - ring) * 120) << 24;
					int cx = ex + EYE / 2, cy = ey + EYE / 2;
					for (int k = 0; k < 24; k++) {
						double ang = k * Math.PI / 12;
						g.fill(cx + (int) Math.round(Math.cos(ang) * r), cy + (int) Math.round(Math.sin(ang) * r), cx + (int) Math.round(Math.cos(ang) * r) + 1, cy + (int) Math.round(Math.sin(ang) * r) + 1, ra | 0x7FD8FF);
					}
				}
				int hop = (int) Math.round(Math.abs(Math.sin(t * 5)) * 2);
				sprite(g, CHEST, x + 1, y + 3 - hop, a | 0xA06A2C);
				g.fill(x + 1, y + 5 - hop, x + 9, y + 6 - hop, a | 0x5E3B14);
				g.fill(x + 4, y + 5 - hop, x + 6, y + 7 - hop, a | 0xFFD84A);
			}
			case "clear" -> {
				for (int i = 0; i < 3; i++) {
					double wave = Math.abs(Math.sin(t * 3 + i * 1.7));
					sprite(g, SPARK, x + i * 6, y + (i % 2) * 6, (int) (wave * 255 * Math.min(1.0, (REACT_MS - age) / 600.0)) << 24 | 0xFFFFFF);
				}
			}
			default -> {}
		}
	}

	/** Frosted clear glass, kept quiet: a soft see-through pane and one thin line of light along the top. */
	static void glass(GuiGraphicsExtractor g, int x, int y, int w, int h, int r, float alpha) {
		roundRect(g, x, y, w, h, r, Math.round(alpha * 0x60) << 24 | 0x1B2434); // just dark enough to read on snow or sky
		roundRect(g, x, y, w, h, r, Math.round(alpha * 0x22) << 24 | 0xE6F4FF); // the milk in the glass
		g.fill(x + r, y, x + w - r, y + 1, Math.round(alpha * 0x70) << 24 | 0xFFFFFF);
	}

	/** Rounded corners from one-pixel rows: the GUI only fills rectangles. */
	static void roundRect(GuiGraphicsExtractor g, int x, int y, int w, int h, int r, int colour) {
		for (int i = 0; i < r; i++) {
			double rise = r - i - 0.5;
			int inset = r - (int) Math.round(Math.sqrt(r * (double) r - rise * rise));
			g.fill(x + inset, y + i, x + w - inset, y + i + 1, colour);
			g.fill(x + inset, y + h - 1 - i, x + w - inset, y + h - i, colour);
		}
		g.fill(x, y + r, x + w, y + h - r, colour);
	}

	private void eye(GuiGraphicsExtractor g, int ex, int ey, EyePose p, long now) {
		var pose = g.pose();
		float c = EYE * 0.49f;
		float move = EYE * 0.022f; // the pupil never leaves the blue of the iris
		pose.pushMatrix();
		pose.translate(ex + c, ey + c);
		// Picked up it swells, hovered it perks up, dropped it wobbles back like a jelly
		double since = (now - droppedAt) / 1000.0;
		float jelly = since < 1.2 ? (float) (0.22 * Math.exp(-6 * since) * Math.cos(20 * since)) : 0f;
		float munch = now < munchUntil ? 0.12f + 0.1f * (float) Math.sin(now / 55.0) : 0f;
		float pop = 1f + munch + 0.08f * p.pop() + (grabbed ? 0.2f : hovered ? 0.1f : 0f) + jelly;
		pose.scale(pop, pop);
		pose.translate(-c, -c);
		layer(g, 0, -1);
		// The iris, pupil and glint follow the gaze; a blink squashes them flat toward the middle line
		pose.pushMatrix();
		float gx = p.gazeX();
		float gy = p.gazeY();
		if (following) {
			// Look at the pointer, easing toward it
			double dx = mouseX - (ex + c);
			double dy = mouseY - (ey + c);
			double d = Math.max(1.0, Math.hypot(dx, dy));
			float k = (float) Math.min(1.0, d / 60.0);
			followX += ((float) (dx / d) * k - followX) * 0.25f;
			followY += ((float) (dy / d) * k - followY) * 0.25f;
			gx = followX;
			gy = followY;
		} else {
			followX = followY = 0f;
			if (now < lookUntil) {
				gx = lookX;
				gy = lookY;
			} else { // it looks where it is going
				gx = Math.max(-1f, Math.min(1f, gx + drift.speedX() * 0.03f));
				gy = Math.max(-1f, Math.min(1f, gy + drift.speedY() * 0.03f));
			}
		}
		// The white and the blue iris stay put; a blink squashes them into the dark backing, and only the pupil looks around
		pose.translate(c, c);
		pose.scale(1f, 1f - 0.92f * p.lid());
		pose.translate(-c, -c);
		layer(g, 1, -1);
		pose.translate(gx * move, gy * move);
		layer(g, 2, -1);
		pose.translate(c, c);
		pose.rotate((float) Math.toRadians(p.orbitDegrees()));
		pose.translate(-c, -c);
		layer(g, 3, -1);
		pose.popMatrix();
		pose.popMatrix();
	}

	private void layer(GuiGraphicsExtractor g, int i, int colour) {
		g.blit(RenderPipelines.GUI_TEXTURED, ids[i], 0, 0, 0f, 0f, EYE, EYE, textureSize, textureSize, textureSize, textureSize, colour);
	}
}
