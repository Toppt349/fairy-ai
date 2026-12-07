package th.fairy.mod;

import net.minecraft.client.Minecraft;
import net.minecraft.client.resources.sounds.SimpleSoundInstance;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundEvents;

/** The game's own sounds, heard only by this player. */
final class Sounds {
	static final SoundEvent SUCK = SoundEvents.ITEM_PICKUP;
	static final SoundEvent OPEN = SoundEvents.CHEST_OPEN;
	static final SoundEvent FOUND = SoundEvents.AMETHYST_BLOCK_CHIME;
	static final SoundEvent DONE = SoundEvents.EXPERIENCE_ORB_PICKUP;
	static final SoundEvent FINISH = SoundEvents.PLAYER_LEVELUP;

	private Sounds() {}

	static void play(SoundEvent sound) {
		play(sound, 1f, 0.5f);
	}

	static void play(SoundEvent sound, float pitch, float volume) {
		Minecraft.getInstance().getSoundManager().play(SimpleSoundInstance.forUI(sound, pitch, volume));
	}
}
