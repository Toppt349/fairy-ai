package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class MovesTest {
	@Test
	void yawFollowsMinecraftsCompass() {
		assertEquals(0f, Moves.yawTo(0, 5), 0.01);
		assertEquals(90f, Moves.yawTo(-5, 0), 0.01); // west
		assertEquals(-90f, Moves.yawTo(5, 0), 0.01); // east
		assertEquals(180f, Math.abs(Moves.yawTo(0, -5)), 0.01);
	}

	@Test
	void pointsProjectWhereTheyAreSeen() {
		float[] ahead = Moves.project(0, 0, 5, 0, 0, 70, 400, 200); // facing south, straight ahead
		assertEquals(200f, ahead[0], 0.01);
		assertEquals(100f, ahead[1], 0.01);
		assertTrue(Moves.project(-1, 0, 5, 0, 0, 70, 400, 200)[0] > 200); // west is to the right
		assertTrue(Moves.project(0, 1, 5, 0, 0, 70, 400, 200)[1] < 100); // higher is higher
		assertEquals(100f, Moves.project(0, -5, 5, 0, 45, 70, 400, 200)[1], 0.01); // looking down at it
		assertTrue(Moves.project(0, 0, -5, 0, 0, 70, 400, 200) == null); // behind
		assertEquals(255, Moves.arrowPixel(32, 30) >>> 24); // solid in the middle
		assertEquals(0, Moves.arrowPixel(1, 1) >>> 24); // clear in the corner
	}

	@Test
	void turnTakesTheShortWayAndSteerIsCapped() {
		assertEquals(-20f, Moves.turn(170, 150), 0.01);
		assertEquals(20f, Moves.turn(170, -170), 0.01);
		assertEquals(30f, Moves.steer(0, 170, 30), 0.01);
		assertEquals(5f, Moves.steer(0, 5, 30), 0.01);
	}

	@Test
	void swapsSortByItemThenBiggerStacksAndLeaveEmptyLast() {
		List<String> items = new ArrayList<>(List.of("", "stone", "apple", "stone", "", "apple", "diamond"));
		List<Integer> counts = new ArrayList<>(List.of(0, 10, 3, 64, 0, 7, 1));
		for (int[] s : Moves.sortSwaps(items, counts)) {
			String it = items.get(s[0]);
			items.set(s[0], items.get(s[1]));
			items.set(s[1], it);
			int c = counts.get(s[0]);
			counts.set(s[0], counts.get(s[1]));
			counts.set(s[1], c);
		}
		assertEquals(List.of("apple", "apple", "diamond", "stone", "stone", "", ""), items);
		assertEquals(List.of(7, 3, 1, 64, 10, 0, 0), counts);
		assertTrue(Moves.sortSwaps(items, counts).isEmpty(), "sorted already: nothing to do");
	}
}
