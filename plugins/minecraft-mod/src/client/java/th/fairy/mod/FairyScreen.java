package th.fairy.mod;

import java.util.function.Consumer;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.Component;

/** The one-line input under the floating panel. Enter sends it to Fairy, Esc closes. */
final class FairyScreen extends Screen {
	private final FairyHud hud;
	private final Consumer<String> send;
	private EditBox input;

	FairyScreen(FairyHud hud, Consumer<String> send) {
		super(Component.literal("Fairy"));
		this.hud = hud;
		this.send = send;
	}

	@Override
	protected void init() {
		input = new EditBox(font, (width - 140) / 2 + 4, hud.inputY + 1, 132, 16, Component.literal("Fairy"));
		input.setBordered(false);
		input.setMaxLength(300);
		input.setHint(FairyHud.thai("คุยกับ Fairy…"));
		addRenderableWidget(input);
		setInitialFocus(input);
	}

	private double grabDx, grabDy;

	@Override
	public void onClose() {
		hud.following = false;
		hud.grabbed = false;
		super.onClose();
	}

	@Override
	public boolean mouseClicked(MouseButtonEvent event, boolean doubleClick) {
		if (hud.overEye(event.x(), event.y())) {
			hud.grabbed = true;
			grabDx = event.x() - (hud.eyeX + FairyHud.EYE / 2.0);
			grabDy = event.y() - (hud.eyeY + FairyHud.EYE / 2.0);
			return true;
		}
		return super.mouseClicked(event, doubleClick);
	}

	@Override
	public boolean mouseDragged(MouseButtonEvent event, double dx, double dy) {
		if (!hud.grabbed) return super.mouseDragged(event, dx, dy);
		hud.moveTo(event.x() - grabDx, event.y() - grabDy, width, height);
		return true;
	}

	@Override
	public boolean mouseReleased(MouseButtonEvent event) {
		if (!hud.grabbed) return super.mouseReleased(event);
		hud.grabbed = false;
		hud.dropped();
		return true;
	}

	/** The world stays sharp behind the talk box: no blur and no dimming. */
	@Override
	public void extractBackground(GuiGraphicsExtractor g, int mouseX, int mouseY, float delta) {}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		int key = event.key();
		if (key == 257 || key == 335) { // Enter, keypad Enter
			String text = input.getValue().strip();
			if (!text.isEmpty()) send.accept(text);
			onClose();
			return true;
		}
		return super.keyPressed(event);
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g, int mouseX, int mouseY, float delta) {
		hud.following = true;
		hud.mouseX = mouseX;
		hud.mouseY = mouseY;
		input.setY(hud.inputY);
		input.setX(Math.max(8, Math.min(width - 140, hud.eyeX + FairyHud.EYE / 2 - 66)));
		// A glass field behind the text; the box itself draws no frame
		FairyHud.glass(g, input.getX() - 4, input.getY() - 2, input.getWidth() + 8, input.getHeight() + 4, 6, 1f);
		super.extractRenderState(g, mouseX, mouseY, delta);
	}
}
