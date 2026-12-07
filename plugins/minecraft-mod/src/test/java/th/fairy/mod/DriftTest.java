package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DriftTest {
	@Test
	void itStaysNearHomeEvenWhenTheViewSpins() {
		var d = new Drift();
		for (int i = 0; i < 2000; i++) {
			d.step(i / 60.0, 1 / 60f, i < 600 ? 90f : 0f, i < 600 ? 60f : 0f);
			assertTrue(Math.abs(d.x()) <= Drift.LIMIT && Math.abs(d.y()) <= Drift.LIMIT);
		}
		assertTrue(Math.abs(d.x()) < 14 && Math.abs(d.y()) < 10, "settled back to its own gentle wandering");
	}

	@Test
	void turningRightLeavesItBehindOnTheLeft() {
		var d = new Drift();
		for (int i = 0; i < 12; i++) d.step(0, 1 / 60f, 8f, 0f);
		assertTrue(d.x() < -3, "x=" + d.x());
		assertTrue(d.tilt() < 0);
	}
}
