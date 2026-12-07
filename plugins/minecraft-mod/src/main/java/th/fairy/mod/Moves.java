package th.fairy.mod;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

/** The pure maths behind walking and sorting, with no game classes so a test can run it. */
public final class Moves {
	private Moves() {}

	/** Minecraft's yaw for a direction: 0 faces +z (south), 90 faces -x (west). */
	/** Where a point (relative to the eyes) shows on a screen of this size, as {x, y}; null when it is behind. */
	public static float[] project(double dx, double dy, double dz, float yaw, float pitch, double verticalFov, int width, int height) {
		double y = Math.toRadians(yaw), p = Math.toRadians(pitch);
		double fx = -Math.sin(y) * Math.cos(p), fy = -Math.sin(p), fz = Math.cos(y) * Math.cos(p); // straight ahead
		double rx = -Math.cos(y), rz = -Math.sin(y); // to the right
		double depth = dx * fx + dy * fy + dz * fz;
		if (depth < 0.1) return null;
		double right = dx * rx + dz * rz, up = dx * -rz * fy + dy * (rz * fx - rx * fz) + dz * rx * fy;
		double focal = height / 2.0 / Math.tan(Math.toRadians(verticalFov) / 2);
		return new float[] {(float) (width / 2.0 + right / depth * focal), (float) (height / 2.0 - up / depth * focal)};
	}

	public static final int ARROW = 64;
	private static final double[][] ARROW_SHAPE = {{32, 9}, {53, 50}, {32, 40}, {11, 50}};

	/** One pixel (ARGB) of the pointer: a smooth kite pointing up, white fading to cyan, a dark edge and a soft glow. */
	public static int arrowPixel(int px, int py) {
		double x = px + 0.5, y = py + 0.5, nearest = 1e9;
		boolean inside = false;
		for (int i = 0, j = ARROW_SHAPE.length - 1; i < ARROW_SHAPE.length; j = i++) {
			double ax = ARROW_SHAPE[j][0], ay = ARROW_SHAPE[j][1], bx = ARROW_SHAPE[i][0], by = ARROW_SHAPE[i][1];
			double t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) * (bx - ax) + (by - ay) * (by - ay))));
			nearest = Math.min(nearest, Math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)));
			if (ay > y != by > y && x < (bx - ax) * (y - ay) / (by - ay) + ax) inside = !inside;
		}
		double d = (inside ? -nearest : nearest) - 3; // 3 px of rounding on every corner
		if (d <= 0) {
			double f = Math.max(0, Math.min(1, (y - 8) / 44.0));
			return argb(255, 255 - (int) (150 * f), 255 - (int) (25 * f), 255);
		}
		if (d <= 4) return argb(215, 14, 40, 62); // the edge that keeps it readable on snow and sky
		double glow = Math.max(0, 1 - (d - 4) / 7);
		return argb((int) (110 * glow * glow), 110, 235, 255);
	}

	private static int argb(int a, int r, int g, int b) {
		return a << 24 | r << 16 | g << 8 | b;
	}

	public static float yawTo(double dx, double dz) {
		return (float) Math.toDegrees(Math.atan2(-dx, dz));
	}

	/** Degrees in (-180, 180]: how far to turn from `from` to `to`. */
	public static float turn(float from, float to) {
		float d = (to - from) % 360f;
		if (d > 180f) d -= 360f;
		if (d <= -180f) d += 360f;
		return d;
	}

	/** One step of turning, at most `max` degrees. */
	public static float steer(float from, float to, float max) {
		float d = turn(from, to);
		return from + Math.max(-max, Math.min(max, d));
	}

	/**
	 * The swaps that put the stacks in order: by item id, bigger stacks first, empty slots last. Stacks of the same item are
	 * not merged (a limit of this version). Each swap is a pair of positions.
	 */
	public static List<int[]> sortSwaps(List<String> items, List<Integer> counts) {
		int n = items.size();
		Integer[] order = new Integer[n];
		for (int i = 0; i < n; i++) order[i] = i;
		Comparator<Integer> by = Comparator
			.comparing((Integer i) -> items.get(i).isEmpty())
			.thenComparing(i -> items.get(i))
			.thenComparing(i -> -counts.get(i))
			.thenComparing(i -> i);
		Arrays.sort(order, by);
		int[] at = new int[n]; // at[p] = which original stack sits at position p now
		for (int i = 0; i < n; i++) at[i] = i;
		List<int[]> swaps = new ArrayList<>();
		for (int i = 0; i < n; i++) {
			int p = i;
			while (at[p] != order[i]) p++;
			if (p == i) continue;
			swaps.add(new int[] {i, p});
			int t = at[i];
			at[i] = at[p];
			at[p] = t;
		}
		return swaps;
	}
}
