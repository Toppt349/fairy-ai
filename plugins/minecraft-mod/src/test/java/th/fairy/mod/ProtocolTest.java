package th.fairy.mod;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ProtocolTest {
	@Test
	void helloUsesSavedTokenInsteadOfCode() {
		var o = Protocol.parse(Protocol.hello("abc", "123456", "1.0", "26.3", "singleplayer", "Steve"));
		assertEquals("hello", o.get("type").getAsString());
		assertEquals(1, o.get("v").getAsInt());
		assertEquals("abc", o.get("token").getAsString());
		assertFalse(o.has("pair"));
	}

	@Test
	void helloUsesCodeWhenThereIsNoToken() {
		var o = Protocol.parse(Protocol.hello(null, "123456", "1.0", "26.3", "multiplayer", "ไทย\"x"));
		assertEquals("123456", o.get("pair").getAsString());
		assertFalse(o.has("token"));
		assertEquals("ไทย\"x", o.get("player").getAsString());
	}

	@Test
	void parseRejectsAnythingThatIsNotATypedObject() {
		assertNull(Protocol.parse("not json"));
		assertNull(Protocol.parse("[1]"));
		assertNull(Protocol.parse("{\"type\":5}"));
		assertNull(Protocol.parse("{}"));
		assertNotNull(Protocol.parse("{\"type\":\"welcome\"}"));
	}

	@Test
	void onlySixDigitCodesAreValid() {
		assertTrue(Protocol.validCode("012345"));
		for (String bad : new String[] {null, "", "12345", "1234567", "12345a", " 12345"}) assertFalse(Protocol.validCode(bad), bad);
	}

	@Test
	void prefixMarksTheLinesForFairy() {
		assertEquals("เปิดเพลง", Protocol.forFairy("ฟ เปิดเพลง"));
		assertEquals("hi", Protocol.forFairy("!F  hi "));
		assertNull(Protocol.forFairy("!f"));
		assertNull(Protocol.forFairy("!f   "));
		assertNull(Protocol.forFairy("hello"));
		assertNull(Protocol.forFairy("ฟาร์ม"));
		assertNull(Protocol.forFairy(null));
	}

	@Test
	void changedKeepsOnlyWhatDiffers() {
		var before = Protocol.parse("{\"type\":\"x\",\"a\":1,\"b\":2}");
		var now = Protocol.parse("{\"type\":\"x\",\"a\":1,\"b\":3,\"c\":4}");
		assertEquals("{\"b\":3,\"c\":4}", Protocol.changed(now, before).toString());
		assertEquals(4, Protocol.changed(now, null).size());
		assertEquals(0, Protocol.changed(now, now).size());
	}

	@Test
	void resultCarriesTheIdAndTheError() {
		var o = Protocol.parse(Protocol.result("i1", false, "no_permission"));
		assertEquals("i1", o.get("id").getAsString());
		assertFalse(o.get("ok").getAsBoolean());
		assertEquals("no_permission", o.get("error").getAsString());
		assertFalse(Protocol.parse(Protocol.result("i2", true, null)).has("error"));
	}
}
