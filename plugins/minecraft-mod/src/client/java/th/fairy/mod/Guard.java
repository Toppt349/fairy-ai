package th.fairy.mod;

import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;

/**
 * An error in one part of the mod must never close the game. Each part runs inside a guard: a failure is logged, a part that
 * fails over and over is switched off for the rest of the session, and a command that fails is answered to Fairy.
 */
final class Guard {
	private static final int GIVE_UP_AFTER = 30; // failures in a row (a second and a half of ticks)
	private static final Map<String, Integer> streak = new HashMap<>();
	private static Consumer<String> tell = s -> {};

	static void tellWith(Consumer<String> notice) {
		tell = notice;
	}

	/** Runs one piece of the mod. Only the client thread calls this. */
	static void run(String part, Runnable work) {
		int bad = streak.getOrDefault(part, 0);
		if (bad >= GIVE_UP_AFTER) return;
		try {
			work.run();
			if (bad > 0) streak.put(part, 0);
		} catch (Exception e) {
			streak.put(part, ++bad);
			if (bad == 1 || bad == GIVE_UP_AFTER) System.out.println("[FairyBridge] " + part + " failed (" + bad + "): " + e);
			if (bad == 1) e.printStackTrace();
			if (bad == GIVE_UP_AFTER) tell.accept(FairyHud.THAI_PROBLEM.replace("%", part));
		}
	}

	/** A command from Fairy that runs on the client thread: if it fails, Fairy is told instead of waiting for nothing. */
	static void later(Bridge bridge, String id, Runnable work) {
		Minecraft.getInstance().execute(() -> {
			try {
				work.run();
			} catch (Exception e) {
				System.out.println("[FairyBridge] command failed: " + e);
				e.printStackTrace();
				bridge.send(Protocol.result(id, false, "mod_error"));
			}
		});
	}
}
