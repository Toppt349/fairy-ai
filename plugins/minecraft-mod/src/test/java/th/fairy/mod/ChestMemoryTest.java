package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import th.fairy.mod.ChestMemory.Stack;

class ChestMemoryTest {
	@Test
	void mergeAddsUpAndSortsMostFirst() {
		var m = ChestMemory.merge(List.of(new Stack("coal", 10), new Stack("diamond", 3), new Stack("coal", 54), new Stack("apple", 3)));
		assertEquals(List.of(new Stack("coal", 64), new Stack("apple", 3), new Stack("diamond", 3)), m);
	}

	@Test
	void rememberGetForgetClear() {
		var mem = new ChestMemory();
		String k = ChestMemory.key("minecraft:overworld", 1, 64, -3);
		assertNull(mem.get(k));
		mem.remember(k, List.of(new Stack("stick", 2), new Stack("stick", 2)), 100);
		assertEquals(List.of(new Stack("stick", 4)), mem.get(k).contents());
		assertEquals(100, mem.get(k).seenTick());
		assertNotEquals(k, ChestMemory.key("minecraft:the_nether", 1, 64, -3));
		mem.forget(k);
		assertNull(mem.get(k));
	}

	@Test
	void memoryComesBackNextTimeAndStaysInItsWorld(@org.junit.jupiter.api.io.TempDir java.nio.file.Path folder) throws java.io.IOException {
		var file = folder.resolve("world").resolve("fairy_chests.json");
		String k = ChestMemory.key("minecraft:overworld", 1, 64, -3);
		var first = new ChestMemory();
		first.open(file);
		first.remember(k, List.of(new Stack("diamond", 3)), 100, java.util.Map.of("diamond", List.of(4)));
		first.close();
		assertTrue(first.keys().isEmpty()); // nothing follows into another world
		var again = new ChestMemory();
		again.open(file);
		assertEquals(List.of(new Stack("diamond", 3)), again.get(k).contents());
		assertEquals(List.of(4), again.get(k).slots().get("diamond"));
		again.forget(k);
		again.open(file);
		assertNull(again.get(k));
		java.nio.file.Files.writeString(file, "not json");
		again.open(file);
		assertTrue(again.keys().isEmpty());
	}

	@Test
	void anOpenedButEmptyChestIsKnownToBeEmpty() {
		var mem = new ChestMemory();
		mem.remember("k", List.of(), 5);
		assertNotNull(mem.get("k"));
		assertTrue(mem.get("k").contents().isEmpty());
	}
}
