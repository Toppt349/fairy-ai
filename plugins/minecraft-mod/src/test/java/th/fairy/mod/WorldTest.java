package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class WorldTest {
	@Test
	void timeCommandsOnlyForKnownValues() {
		assertEquals("time set day", World.timeCommand("day"));
		assertEquals("time set 5000", World.timeCommand("5000"));
		assertEquals("time set 0", World.timeCommand("0"));
		for (String bad : new String[] {null, "", "sunset", "-5", "5 ", "day; op me", "1.5", "99999999", "240001"}) assertNull(World.timeCommand(bad), bad);
	}

	@Test
	void expectedTimeWrapsAndRejects() {
		assertEquals(6000, World.expectedTime("noon"));
		assertEquals(1000, World.expectedTime("25000"));
		assertEquals(-1, World.expectedTime("x"));
	}

	@Test
	void timeNearToleratesTheRunningClockAndWraps() {
		assertTrue(World.timeNear(6050, 6000));
		assertTrue(World.timeNear(6000 + World.DAY * 3, 6000));
		assertFalse(World.timeNear(7000, 6000));
		assertTrue(World.timeNear(20, 23990));
		assertTrue(World.timeNear(23990, 20));
	}

	@Test
	void weather() {
		assertEquals("weather rain", World.weatherCommand("rain"));
		assertNull(World.weatherCommand("snow"));
		assertNull(World.weatherCommand("rain 100"));
		assertTrue(World.weatherIs("clear", false, false));
		assertFalse(World.weatherIs("clear", true, false));
		assertTrue(World.weatherIs("thunder", true, true));
		assertFalse(World.weatherIs("rain", true, true));
		assertFalse(World.weatherIs("hail", false, false));
	}
}
