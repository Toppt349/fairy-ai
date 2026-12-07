package th.fairy.mod;

/** How the floating eye moves at a moment. Pure maths of the clock, so it needs no game and is the same every run. */
public record EyePose(float gazeX, float gazeY, float lid, float orbitDegrees, float glow, float pop) {
	public enum State { IDLE, THINKING, SPEAKING }

	private static final long BLINK_EVERY_MS = 4200;
	private static final long BLINK_MS = 180;

	public static EyePose at(long ms, State state) {
		double t = ms;
		float gx = (float) (0.6 * Math.sin(t * 0.00071) + 0.4 * Math.sin(t * 0.0013 + 1.7));
		float gy = (float) (0.5 * Math.sin(t * 0.0009 + 0.4) + 0.3 * Math.sin(t * 0.0017));
		long cycle = ms / BLINK_EVERY_MS;
		long phase = ms % BLINK_EVERY_MS - cycle * 977 % 2500; // the next blink comes a little earlier or later each time
		float lid = phase >= 0 && phase < BLINK_MS ? (float) Math.sin(Math.PI * phase / BLINK_MS) : 0f;
		float orbit = 0f;
		float glow = 0.45f;
		float pop = 0f;
		switch (state) {
			case THINKING -> {
				// The glint runs one lap and is back where it started at the end of every lap
				double lap = (t % 1800) / 1800;
				orbit = (float) (360 * lap * lap * lap * (lap * (lap * 6 - 15) + 10));
				glow = 0.6f;
				gx *= 0.4f;
				gy = gy * 0.4f - 0.4f;
			}
			case SPEAKING -> {
				glow = (float) (0.48 + 0.28 * Math.sin(t * 0.012));
				pop = (float) (0.5 + 0.5 * Math.sin(t * 0.012));
			}
			default -> {}
		}
		return new EyePose(Math.max(-1f, Math.min(1f, gx)), Math.max(-1f, Math.min(1f, gy)), lid, orbit, glow, pop);
	}
}
