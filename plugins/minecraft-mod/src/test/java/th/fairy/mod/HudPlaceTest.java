package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class HudPlaceTest {
	@Test
	void placeStaysOnTheScreen() {
		var p = new HudPlace(-3f, 9f);
		assertEquals(0f, p.fx());
		assertEquals(1f, p.fy());
		assertEquals(0.5f, new HudPlace(Float.NaN, 0f).fx());
	}

	@Test
	void panelGrowsUpwardInTheLowerHalf() {
		assertTrue(new HudPlace(0.5f, 0.1f).panelBelow());
		assertFalse(new HudPlace(0.5f, 0.9f).panelBelow());
	}

	@Test
	void savesAndReadsBackAndSurvivesGarbage() {
		var p = new HudPlace(0.25f, 0.75f);
		assertEquals(p, HudPlace.fromJson(p.toJson()));
		for (String bad : new String[] {"", "nope", "[]", "{}", "{\"fx\":\"a\"}"}) assertEquals(HudPlace.DEFAULT, HudPlace.fromJson(bad), bad);
	}
}
