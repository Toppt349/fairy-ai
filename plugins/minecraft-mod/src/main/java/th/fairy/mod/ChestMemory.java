package th.fairy.mod;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** What the player really saw inside each chest when they opened it. Never read from the world behind their back. */
public final class ChestMemory {
	public record Stack(String item, int count) {}

	/** slots: for each item, where in the chest it lay (0 is the top left slot). */
	public record Entry(List<Stack> contents, long seenTick, Map<String, List<Integer>> slots) {}

	private final Map<String, Entry> seen = new HashMap<>();
	private Path file; // where this world's memory is kept; null outside a world

	/** Entering a world: bring back what was seen there before. A missing or damaged file just means nothing yet. */
	public synchronized void open(Path file) {
		seen.clear();
		this.file = file;
		if (!Files.exists(file)) return;
		try {
			Map<String, Entry> kept = new Gson().fromJson(Files.readString(file), new TypeToken<Map<String, Entry>>() {}.getType());
			if (kept == null) return;
			kept.forEach((key, e) -> {
				if (e != null && e.contents() != null && e.slots() != null) seen.put(key, e);
			});
		} catch (IOException | RuntimeException e) {
			System.out.println("[FairyBridge] chest memory not read: " + e);
		}
	}

	/** Leaving the world: keep it for next time and carry nothing into another one. */
	public synchronized void close() {
		save();
		file = null;
		seen.clear();
	}

	private void save() {
		if (file == null) return;
		try {
			Files.createDirectories(file.getParent());
			Path draft = file.resolveSibling(file.getFileName() + ".tmp");
			Files.writeString(draft, new Gson().toJson(seen));
			Files.move(draft, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			System.out.println("[FairyBridge] chest memory not saved: " + e);
		}
	}

	public static String key(String dim, int x, int y, int z) {
		return dim + "|" + x + "|" + y + "|" + z;
	}

	/** Same items added up, most first. */
	public static List<Stack> merge(List<Stack> stacks) {
		Map<String, Integer> total = new HashMap<>();
		for (Stack s : stacks) total.merge(s.item(), s.count(), Integer::sum);
		List<Stack> out = new ArrayList<>();
		total.forEach((item, count) -> out.add(new Stack(item, count)));
		out.sort((a, b) -> b.count() != a.count() ? Integer.compare(b.count(), a.count()) : a.item().compareTo(b.item()));
		return out;
	}

	public synchronized void remember(String key, List<Stack> stacks, long tick) {
		remember(key, stacks, tick, Map.of());
	}

	public synchronized void remember(String key, List<Stack> stacks, long tick, Map<String, List<Integer>> slots) {
		Entry now = new Entry(merge(stacks), tick, slots);
		Entry before = seen.put(key, now);
		// an open chest is read every tick: write only when what is in it changed
		if (before == null || !before.contents().equals(now.contents()) || !before.slots().equals(now.slots())) save();
	}

	public synchronized Entry get(String key) {
		return seen.get(key);
	}

	public synchronized void forget(String key) {
		if (seen.remove(key) != null) save();
	}

	public synchronized java.util.Set<String> keys() {
		return java.util.Set.copyOf(seen.keySet());
	}
}
