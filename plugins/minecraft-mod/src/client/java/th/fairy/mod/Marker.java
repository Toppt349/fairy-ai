package th.fairy.mod;

import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;

/**
 * A real 3D item that spins over a chest and glows through walls. It exists only in this player's game: the server never hears
 * of it, so nothing can be picked up or duplicated.
 */
final class Marker extends ItemEntity {
	Marker(ClientLevel level, double x, double y, double z, ItemStack stack, int id) {
		super(level, x, y, z, stack, 0, 0, 0);
		setId(id);
		setNoGravity(true);
	}

	@Override
	public void tick() {
		// no physics: it stays where it was put; the renderer still spins and bobs it from its age
	}

	@Override
	public boolean isCurrentlyGlowing() {
		return true;
	}
}
