import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from PIL import Image

from fairy import uia
from fairy.agent import Element, screen_state
from fairy.freefall import targeting
from fairy.freefall.core.capture.gate import encode_jpeg
from fairy.freefall.core.commands import NORM1000, PIXELS
from fairy.freefall.core.types import DisplayGeometry, Frame
from fairy.freefall.drive import Planner
from fairy.live_bridge import GeminiLiveWorker


def frame(change=None):
    image = Image.new("RGB", (400, 250), "white")
    if change:
        image.paste("black", change)
    return Frame(encode_jpeg(image), 400, 250, 0, display=DisplayGeometry(0, -800, 0, 800, 500, 1))


TREE = (
    "Focused Window:\nDemo  0  Normal  800  600  7\nOpened Windows:\nUI Tree:\n"
    ' ├── window "Demo"\n │ ├── (300,205) button "OK" [bounds=250,190,350,220] [row=A]'
)


class TargetTests(unittest.IsolatedAsyncioTestCase):
    def test_native_snapshot_preserves_negative_bounds(self):
        rect = SimpleNamespace(left=-490, right=-310, top=210, bottom=290)
        button = SimpleNamespace(
            Name="OK", IsOffscreen=False, BoundingRectangle=rect, ControlTypeName="ButtonControl"
        )
        window = SimpleNamespace(
            Name="Demo",
            IsOffscreen=False,
            BoundingRectangle=rect,
            NativeWindowHandle=7,
            GetChildren=lambda: [button],
        )
        root = SimpleNamespace(GetChildren=lambda: [window])
        api = SimpleNamespace(GetForegroundControl=lambda: window, GetRootControl=lambda: root)
        button.AutomationId = "confirmButton"
        tree = uia.Internal(api)._snapshot()
        (item,) = screen_state(tree)[2]
        self.assertEqual(item.bounds, (-490, 210, -310, 290))
        self.assertEqual(item.automation_id, "confirmButton")
        self.assertEqual((item.x, item.y), (-400, 250))

    async def test_detail_crop_roundtrip_on_secondary_display(self):
        sample = frame()
        sample.meta["foreground"] = 17
        sizes = []

        async def stream(messages, **kwargs):
            with Image.open(BytesIO(messages[0].images[0])) as image:
                sizes.append(image.size)
            yield '{"action":"click","x":500,"y":500}'

        host = SimpleNamespace(
            target=17, displays=[], boxes=[(-800, 0, 0, 500)], check=lambda: None
        )
        agent = SimpleNamespace(goal="click icon", provider=SimpleNamespace(stream=stream))
        with (
            patch("fairy.freefall.drive.provider_sees", return_value=True),
            patch("fairy.freefall.drive.displays.list_displays", return_value=[]),
            patch("fairy.apps.foreground", return_value=17),
            patch("fairy.freefall.drive.grab", return_value=Image.new("RGB", (800, 500), "white")),
        ):
            planner = Planner(agent, host)
            planner.coordinate_space = PIXELS
            self.assertEqual(await planner.refine_click("click 200 125", sample), "click 200 125\n")
        self.assertEqual(sizes, [(400, 248)])  # The 200x124 crop, enlarged

    def test_bounds_and_half_open_edges(self):
        (item,) = screen_state(TREE)[2]
        self.assertEqual(item.row, "A")
        self.assertEqual(targeting.hits([item], (250, 190)), [item])
        self.assertFalse(targeting.hits([item], (350, 190)))
        self.assertIsNone(screen_state(TREE.replace("250,190", "240,190"))[2][0].bounds)
        item.role = "edit"
        self.assertFalse(targeting.hits([item], (251, 195)))

    def test_negative_monitor_and_crop(self):
        button = Element(-400, 250, "button", "OK", bounds=(-450, 225, -350, 275))
        self.assertIsNone(targeting.closeup(510, 500, 1000, 1000, frame(), [button]))
        crop = targeting.closeup(998, 1, 1000, 1000, frame(), [button])
        self.assertEqual((crop["x"], crop["y"], crop["w"]), (750, 0, 250))

    def test_click_evidence_ignores_distant_motion(self):
        self.assertTrue(targeting.same_patch(frame(), frame((0, 0, 65, 55)), (-400, 250)))
        self.assertFalse(targeting.same_patch(frame(), frame((190, 120, 210, 140)), (-400, 250)))

    async def test_automatic_zoom_pixel_and_grid(self):
        for space, expected in [(PIXELS, "click 200 125\n"), (NORM1000, "click 500 500 left x1\n")]:
            planner = SimpleNamespace(
                vision=True,
                zoom_left=3,
                coordinate_space=space,
                mark_elements={},
                provider=None,
                grounder=None,
                inspect_target=AsyncMock(return_value="click 500 500 left x1\n"),
            )
            result = await Planner.refine_click(planner, "click 150 120\n", frame())
            self.assertEqual(result, expected)
            planner.inspect_target.assert_awaited_once()
            near = "click 190 120\n" if space == PIXELS else "click 480 490\n"  # The close-up agrees
            self.assertEqual(await Planner.refine_click(planner, near, frame()), near)
            planner.grounder = object()  # A separate pointing model has the last word
            self.assertEqual(await Planner.refine_click(planner, near, frame()), expected)
            planner.inspect_target.return_value = "click 500 500 right x2\n"
            self.assertEqual(
                await Planner.refine_click(planner, "click 190 120\n", frame()), "wait 150\n"
            )

    async def test_ocr_only_repeats_requested_text(self):
        words = [Element(100, 125, "ocr", name) for name in ("Example", "private")]
        with (
            patch.object(targeting.ocr_elements, "available", return_value=True),
            patch.object(
                targeting.ocr_elements, "scan_png_elements", AsyncMock(return_value=words)
            ),
        ):
            self.assertEqual(
                await targeting.ocr_hints(frame(), "click Example", True),
                ["OCR only 'Example' @(250,500)"],
            )

    async def test_live_click_snaps_to_same_bounds(self):
        session = SimpleNamespace(target=7, call=AsyncMock())
        with (
            patch("fairy.live_bridge.apps.foreground", return_value=7),
            patch("fairy.live_bridge.desktop_control.snapshot_text", return_value=TREE),
        ):
            result = await GeminiLiveWorker._exec_native(
                None,
                session,
                "click_screen",
                dict(x=320, y=340, double=False, right=False),
                800,
                600,
            )
        self.assertEqual(result["clicked"], [300, 205])
        session.call.assert_awaited_with("Click", loc=[300, 205], button="left", clicks=1)
