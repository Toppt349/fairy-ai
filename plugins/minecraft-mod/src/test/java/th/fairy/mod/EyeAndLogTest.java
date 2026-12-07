package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class EyeAndLogTest {
	@Test
	void poseStaysInRangeAndIsRepeatable() {
		for (var state : EyePose.State.values()) {
			for (long ms = 0; ms < 60000; ms += 37) {
				var p = EyePose.at(ms, state);
				assertTrue(Math.abs(p.gazeX()) <= 1 && Math.abs(p.gazeY()) <= 1);
				assertTrue(p.lid() >= 0 && p.lid() <= 1);
				assertTrue(p.glow() >= 0 && p.glow() <= 1);
				assertEquals(p, EyePose.at(ms, state));
			}
		}
	}

	@Test
	void theEyeBlinksNowAndThenButIsMostlyOpen() {
		int closed = 0, total = 0;
		for (long ms = 0; ms < 60000; ms += 10, total++) if (EyePose.at(ms, EyePose.State.IDLE).lid() > 0.5f) closed++;
		assertTrue(closed > 0, "never blinked");
		assertTrue(closed < total / 20, "blinks too much");
	}

	@Test
	void theGlintLapEndsWhereItStarted() {
		assertEquals(0f, EyePose.at(0, EyePose.State.THINKING).orbitDegrees(), 0.001);
		assertEquals(360f, EyePose.at(1799, EyePose.State.THINKING).orbitDegrees(), 1f);
		assertEquals(0f, EyePose.at(5000, EyePose.State.IDLE).orbitDegrees());
	}

	@Test
	void logKeepsTheLastLinesAndFades() {
		var log = new ChatLog();
		assertEquals(0f, log.opacity(0, false));
		for (int i = 0; i < 9; i++) log.add("line " + i, i % 2 == 0, i * 100L);
		log.add("   ", false, 1000);
		log.add(null, false, 1000);
		assertEquals(ChatLog.KEEP, log.lines().size());
		assertEquals("line 8", log.lines().get(ChatLog.KEEP - 1).text());
		assertEquals(1f, log.opacity(800 + ChatLog.SHOWN_MS, false));
		assertEquals(0.5f, log.opacity(800 + ChatLog.SHOWN_MS + ChatLog.FADE_MS / 2, false), 0.01);
		assertEquals(0f, log.opacity(800 + ChatLog.SHOWN_MS + ChatLog.FADE_MS, false));
		assertEquals(1f, log.opacity(999999, true));
	}
}
