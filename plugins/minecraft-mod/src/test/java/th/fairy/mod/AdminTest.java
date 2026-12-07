package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class AdminTest {
	@Test
	void listedRequestsBecomeCommands() {
		assertEquals("gamemode creative", Admin.command("gamemode", "creative"));
		assertEquals("give @s minecraft:diamond 5", Admin.command("give", "diamond 5"));
		assertEquals("gamerule keep_inventory true", Admin.command("keep_inventory", "on"));
		assertEquals("tp @s 10 70 -3", Admin.command("teleport", "10 70 -3"));
	}

	@Test
	void anythingElseIsRefused() {
		assertNull(Admin.command("op", "me"));
		assertNull(Admin.command("kill", "@a"));
		assertNull(Admin.command("gamemode", "creative @a"));
		assertNull(Admin.command("give", "diamond 5000"));
		assertNull(Admin.command("give", "diamond{x:1} 1"));
		assertNull(Admin.command("teleport", "0 999 0"));
		assertNull(Admin.command("xp", "-5"));
	}
}
