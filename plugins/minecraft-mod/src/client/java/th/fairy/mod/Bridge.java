package th.fairy.mod;

import com.google.gson.JsonObject;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletionStage;
import java.util.function.Consumer;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;

/** One WebSocket to Fairy on this computer. Talks only to Protocol.DEFAULT_URL; the token lives in the Fabric config folder. */
public final class Bridge {
	private static final Path TOKEN = FabricLoader.getInstance().getConfigDir().resolve("fairy_bridge.token");
	private static final String VERSION = FabricLoader.getInstance().getModContainer("fairy_bridge").map(m -> m.getMetadata().getVersion().getFriendlyString()).orElse("?");

	private static final String MC_VERSION = FabricLoader.getInstance().getModContainer("minecraft").map(m -> m.getMetadata().getVersion().getFriendlyString()).orElse("?");

	private final HttpClient http = HttpClient.newHttpClient();
	private volatile WebSocket socket;
	private volatile boolean stopped;
	private volatile boolean welcomed;
	private volatile Consumer<String> say = text -> {};
	private volatile Handler handler = (type, message, id) -> false;

	/** Another part of the mod that understands some commands. Returns true when it took the command and will send the result itself. */
	public interface Handler {
		boolean handle(String type, JsonObject message, String id);
	}

	public void onCommand(Handler handler) {
		this.handler = handler;
	}

	private java.util.concurrent.CompletableFuture<?> tail = java.util.concurrent.CompletableFuture.completedFuture(null);

	public boolean connected() {
		return socket != null && welcomed;
	}

	/** WebSocket allows one send at a time, so sends are chained. Dropped silently when Fairy is not there. */
	public synchronized boolean send(String text) {
		WebSocket ws = socket;
		if (ws == null || !welcomed) return false;
		tail = tail.handle((a, b) -> null).thenCompose(v -> ws.sendText(text, true));
		return true;
	}

	/** Called on every thread: put what the user should read in the game chat (this side only). */
	public void onSay(Consumer<String> say) {
		this.say = say;
	}

	/** Start the keep-alive loop. Without a saved token nothing is sent: the user must pair first. */
	public void start() {
		Thread loop = new Thread(() -> {
			while (!stopped) {
				if (socket == null && Files.exists(TOKEN)) connect(null);
				sleep(5000);
			}
		}, "fairy-bridge");
		loop.setDaemon(true);
		loop.start();
	}

	public void pair(String code) {
		if (!Protocol.validCode(code)) {
			say.accept("Fairy: the code is 6 digits");
			return;
		}
		connect(code);
	}

	private synchronized void connect(String code) {
		if (socket != null) return;
		String token = code == null ? read() : null;
		if (code == null && token == null) return;
		var listener = new Listener();
		try {
			http.newWebSocketBuilder().buildAsync(URI.create(Protocol.DEFAULT_URL), listener).thenAccept(ws -> {
				socket = ws;
				ws.sendText(Protocol.hello(token, code, VERSION, MC_VERSION, kind(), player()), true);
			}).exceptionally(error -> {
				if (code != null) say.accept("Fairy: cannot reach the Fairy app (is the Minecraft page switched on?)");
				return null;
			});
		} catch (RuntimeException error) {
			if (code != null) say.accept("Fairy: cannot connect");
		}
	}

	private static String kind() {
		var mc = Minecraft.getInstance();
		return mc.getSingleplayerServer() != null ? "singleplayer" : mc.getCurrentServer() != null ? "multiplayer" : "none";
	}

	private static String player() {
		var user = Minecraft.getInstance().getUser();
		return user == null ? "" : user.getName();
	}

	private static String read() {
		try {
			String text = Files.readString(TOKEN).strip();
			return text.isEmpty() ? null : text;
		} catch (java.io.IOException e) {
			return null;
		}
	}

	private static void sleep(long ms) {
		try {
			Thread.sleep(ms);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}
	}

	private final class Listener implements WebSocket.Listener {
		private final StringBuilder part = new StringBuilder();

		@Override
		public void onOpen(WebSocket ws) {
			ws.request(1);
		}

		@Override
		public CompletionStage<?> onText(WebSocket ws, CharSequence data, boolean last) {
			part.append(data);
			if (last) {
				String text = part.toString();
				part.setLength(0);
				handle(text);
			}
			ws.request(1);
			return null;
		}

		private void handle(String text) {
			JsonObject message = Protocol.parse(text);
			if (message == null) return;
			String type = message.get("type").getAsString();
			if (!"welcome".equals(type)) {
				if (welcomed) command(type, message);
				return;
			}
			welcomed = true;
			var token = message.get("token");
			if (token != null && token.isJsonPrimitive()) {
				try {
					Files.writeString(TOKEN, token.getAsString());
				} catch (java.io.IOException e) {
					say.accept("Fairy: connected, but the token could not be saved");
				}
			}
			say.accept("Fairy: connected");
		}

		private void command(String type, JsonObject message) {
			var id = message.get("id");
			String ident = id != null && id.isJsonPrimitive() ? id.getAsString() : null;
			boolean ok = false;
			String error = "unknown_command";
			try {
				if (ident != null && handler.handle(type, message, ident)) return;
			} catch (RuntimeException e) { // thrown out of here it would drop the whole link
				System.out.println("[FairyBridge] command failed: " + e);
				send(Protocol.result(ident, false, "mod_error"));
				return;
			}
			if ("say".equals(type)) {
				var words = message.get("text");
				if (words != null && words.isJsonPrimitive()) {
					say.accept(words.getAsString());
					ok = true;
					error = null;
				} else {
					error = "bad_text";
				}
			}
			if (ident != null) send(Protocol.result(ident, ok, error));
		}

		@Override
		public CompletionStage<?> onClose(WebSocket ws, int status, String reason) {
			socket = null;
			welcomed = false;
			// 1008 "auth": Fairy no longer knows this token, so pairing again is the only way
			if (status == 1008 && "auth".equals(reason)) {
				try {
					Files.deleteIfExists(TOKEN);
				} catch (java.io.IOException ignored) {}
				say.accept("Fairy: not paired any more. Type /fairy pair <code> (the code is on Fairy's Minecraft page)");
			}
			return null;
		}

		@Override
		public void onError(WebSocket ws, Throwable error) {
			socket = null;
			welcomed = false;
		}
	}
}
