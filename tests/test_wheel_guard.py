import unittest
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from fairy import widgets


def wheel(widget, delta=-120):
    """One notch of the mouse wheel over the middle of a widget, delivered the way the system delivers it."""
    centre = QPointF(widget.rect().center())
    event = QWheelEvent(
        centre,
        QPointF(widget.mapToGlobal(centre.toPoint())),
        QPoint(0, 0),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(widget, event)
    return event


class WheelGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        widgets.guard_wheel()

    def setUp(self):
        self.page = QScrollArea()
        self.page.colors = SimpleNamespace(
            muted="#999999"
        )  # What the app's own drop-down paints with
        self.page.setWidgetResizable(True)
        self.page.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        column = QVBoxLayout(holder)
        self.combo = widgets.Select()
        self.combo.addItems(["a", "b", "c", "d"])
        self.plain_combo = QComboBox()
        self.plain_combo.addItems(["a", "b", "c", "d"])
        self.spin = QSpinBox()
        self.spin.setRange(0, 100)
        self.spin.setValue(50)
        self.decimal = QDoubleSpinBox()
        self.decimal.setValue(1.5)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(40)
        self.tabs = QTabBar()
        for name in ("one", "two", "three"):
            self.tabs.addTab(name)
        for control in (
            self.combo,
            self.plain_combo,
            self.spin,
            self.decimal,
            self.slider,
            self.tabs,
        ):
            column.addWidget(control)
            column.addSpacing(400)  # A long page: there is something to scroll
        self.page.setWidget(holder)
        self.page.resize(420, 500)
        self.page.show()
        self.addCleanup(self.page.close)
        QTest.qWait(30)

    def test_the_wheel_changes_no_control(self):
        for control in (
            self.combo,
            self.plain_combo,
            self.spin,
            self.decimal,
            self.slider,
            self.tabs,
        ):
            self.page.ensureWidgetVisible(control)
            QTest.qWait(10)
            for delta in (-120, 120, -240):
                wheel(control, delta)
        self.assertEqual(self.combo.currentIndex(), 0)
        self.assertEqual(self.plain_combo.currentIndex(), 0)
        self.assertEqual(self.spin.value(), 50)
        self.assertEqual(self.decimal.value(), 1.5)
        self.assertEqual(self.slider.value(), 40)
        self.assertEqual(self.tabs.currentIndex(), 0)

    def test_the_wheel_over_a_control_scrolls_the_page_instead(self):
        bar = self.page.verticalScrollBar()
        self.assertEqual(bar.value(), 0)
        self.assertGreater(bar.maximum(), 0)
        self.page.ensureWidgetVisible(self.combo)
        QTest.qWait(10)
        before = bar.value()
        event = wheel(self.combo, -120)
        self.assertTrue(event.isAccepted())  # Nothing is left for the control to do
        self.assertGreater(bar.value(), before)
        self.assertEqual(self.combo.currentIndex(), 0)

    def test_the_wheel_over_the_number_inside_a_spin_box_scrolls_the_page_too(self):
        bar = self.page.verticalScrollBar()
        self.page.ensureWidgetVisible(self.spin)
        QTest.qWait(10)
        before = bar.value()
        wheel(self.spin.lineEdit(), -120)
        self.assertGreater(bar.value(), before)
        self.assertEqual(self.spin.value(), 50)

    def test_a_control_outside_any_page_just_ignores_the_wheel(self):
        lone = QSpinBox()
        lone.setValue(7)
        lone.show()
        self.addCleanup(lone.close)
        wheel(lone, -120)
        wheel(lone.lineEdit(), 120)
        self.assertEqual(lone.value(), 7)

    def test_the_wheel_still_scrolls_ordinary_text(self):
        from PySide6.QtWidgets import QPlainTextEdit

        box = QPlainTextEdit(" ".join(f"line{n}" + chr(10) for n in range(200)))
        box.resize(300, 150)
        box.show()
        self.addCleanup(box.close)
        QTest.qWait(10)
        wheel(box.viewport(), -120)
        self.assertGreater(box.verticalScrollBar().value(), 0)

    def test_other_widgets_are_not_touched_and_keyboard_choices_still_work(self):
        self.combo.setCurrentIndex(2)
        self.assertEqual(self.combo.currentText(), "c")
        self.spin.stepUp()
        self.assertEqual(self.spin.value(), 51)
        self.slider.setValue(70)
        self.assertEqual(self.slider.value(), 70)
        self.tabs.setCurrentIndex(2)
        self.assertEqual(self.tabs.currentIndex(), 2)

    def test_turning_it_on_twice_installs_one_filter(self):
        first = widgets._guard
        widgets.guard_wheel()
        self.assertIs(widgets._guard, first)


if __name__ == "__main__":
    unittest.main()
