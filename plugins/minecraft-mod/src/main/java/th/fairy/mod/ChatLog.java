package th.fairy.mod;

import java.util.ArrayList;
import java.util.List;

/** What the floating panel shows: the last few lines of the talk, fading some seconds after the last one. */
public final class ChatLog {
	public record Line(String text, boolean mine, long atMs) {}

	public static final int KEEP = 6;
	public static final long SHOWN_MS = 9000;
	public static final long FADE_MS = 1500;

	private final List<Line> lines = new ArrayList<>();

	public synchronized void add(String text, boolean mine, long nowMs) {
		if (text == null || text.isBlank()) return;
		lines.add(new Line(text.strip(), mine, nowMs));
		if (lines.size() > KEEP) lines.remove(0);
	}

	public synchronized List<Line> lines() {
		return List.copyOf(lines);
	}

	/** 1 while fresh, then falling to 0; `open` (the input is up) keeps it fully shown. */
	public synchronized float opacity(long nowMs, boolean open) {
		if (lines.isEmpty()) return 0f;
		if (open) return 1f;
		long age = nowMs - lines.get(lines.size() - 1).atMs();
		if (age <= SHOWN_MS) return 1f;
		return Math.max(0f, 1f - (age - SHOWN_MS) / (float) FADE_MS);
	}
}
