package th.fairy.mod;

/**
 * How the eye floats around its resting place: it wanders slowly on its own, lags behind when the view turns and settles back
 * like something hanging on a soft spring. Offsets are in GUI pixels. Pure maths, so it is testable alone.
 */
public final class Drift {
	public static final float LIMIT = 26f;
	private float x, y, vx, vy;

	/** dt in seconds; yaw/pitch: how many degrees the player's view turned since the last step. */
	public void step(double seconds, float dt, float yaw, float pitch) {
		dt = Math.max(0f, Math.min(0.05f, dt));
		float wantX = (float) (8 * Math.sin(seconds * 0.53) + 3 * Math.sin(seconds * 1.31 + 2));
		float wantY = (float) (5 * Math.sin(seconds * 0.71 + 1) + 2 * Math.sin(seconds * 1.9));
		vx += -clamp(yaw, 25) * 2.2f; // turning right leaves it behind on the left
		vy += -clamp(pitch, 15) * 1.6f;
		vx += ((wantX - x) * 22f - vx * 4.5f) * dt;
		vy += ((wantY - y) * 22f - vy * 4.5f) * dt;
		x = clamp(x + vx * dt, LIMIT);
		y = clamp(y + vy * dt, LIMIT);
	}

	private static float clamp(float v, float limit) {
		return Math.max(-limit, Math.min(limit, v));
	}

	public float x() {
		return x;
	}

	public float y() {
		return y;
	}

	/** It leans into the direction it travels, in radians. */
	public float tilt() {
		return clamp(vx * 0.006f, 0.35f);
	}

	public float speedX() {
		return vx;
	}

	public float speedY() {
		return vy;
	}
}
