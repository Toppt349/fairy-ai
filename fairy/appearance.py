import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase

FONT_FAMILY = "IBM Plex Sans Thai"
FONTS = Path(__file__).with_name("assets") / "fonts"


@cache
def load_fonts() -> bool:
    """Register the bundled OFL Thai/Latin family once per process."""
    loaded = [
        QFontDatabase.addApplicationFont(str(path))
        for path in sorted(FONTS.glob("IBMPlexSansThai-*.ttf"))
    ]
    return any(index >= 0 for index in loaded)


@dataclass(frozen=True)
class Palette:
    shell: str
    sidebar: str
    surface: str
    hover: str
    line: str
    text: str
    muted: str
    accent: str
    accent_hover: str
    ink: str
    danger: str
    hero_start: str
    hero_end: str
    violet: str
    finish: str = "clear"  # The panes: "clear" glass, "frosted" glass, or "off" (solid cards)


DARK = Palette(
    "#080B16",
    "#0C1122",
    "#121A31",
    "#1B2443",
    "#26314F",
    "#EEF3FF",
    "#93A0BD",
    "#62E6FF",
    "#A3F2FF",
    "#04131A",
    "#FF6E7C",
    "#121A35",
    "#231F4D",
    "#A68BFA",
)
LIGHT = Palette(
    "#eef2fa",
    "#e3ebf9",
    "#fafcff",
    "#dbe6f8",
    "#c5d2e9",
    "#182542",
    "#455571",
    "#0c6278",
    "#154d61",
    "#ffffff",
    "#9e2138",
    "#edf4ff",
    "#d5e4fc",
    "#66499c",
)


# Design tokens shared by Qt style sheets and custom painting.
SPACE = (4, 8, 12, 16, 20, 24, 32, 40)
RADIUS = {"small": 8, "control": 11, "card": 16, "panel": 20, "pill": 18}
TYPE = {"caption": 12, "label": 13, "body": 15, "title": 17, "heading": 24, "display": 38}
MOTION = {"fast": 120, "base": 200, "slow": 320}
SIDEBAR_WIDE = 244
SIDEBAR_NARROW = 68


def rgba(color: str, alpha: float) -> str:
    color = color.lstrip("#")
    red, green, blue = (int(color[index : index + 2], 16) for index in (0, 2, 4))
    return f"rgba({red},{green},{blue},{round(alpha * 255)})"


SCALE_STEPS = ((2300, 1.25), (1700, 1.12), (0, 1.0))


def scale_for(width: int) -> float:
    """How much larger the text is on a wide window: steps, so the style is not rebuilt on every pixel."""
    return next(scale for floor, scale in SCALE_STEPS if width >= floor)


def scaled(css: str, factor: float) -> str:
    """The stylesheet with every font-size multiplied by `factor` (sizes only; boxes follow their text)."""
    if abs(factor - 1.0) < 0.01:
        return css
    return re.sub(
        r"font-size:\s*(\d+(?:\.\d+)?)px",
        lambda m: f"font-size: {round(float(m.group(1)) * factor)}px",
        css,
    )


def glass_stops(p: Palette) -> tuple[tuple[str, float], ...]:
    """(colour, opacity) of a pane at its top, middle and foot.

    Clear glass is nearly invisible inside (a white veil on a dark window looks like fog, so there is hardly any);
    frosted glass is a solid-looking tint of the theme; "off" is a plain solid card.
    """
    light = QColor(p.shell).lightness() > 128
    if p.finish == "off":
        return ((p.surface, 1.0),) * 3
    if p.finish == "frosted":
        tone, amounts = ("#ffffff", (0.92, 0.86, 0.89)) if light else (p.hover, (0.86, 0.74, 0.80))
    else:
        tone, amounts = "#ffffff", (0.36, 0.08, 0.16) if light else (0.035, 0.0, 0.012)
    return tuple((tone, amount) for amount in amounts)


def glass(p: Palette) -> str:
    """A style-sheet fill for a pane."""
    top, middle, foot = (rgba(colour, amount) for colour, amount in glass_stops(p))
    return f"qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {top},stop:0.45 {middle},stop:1 {foot})"


def glass_edge(p: Palette) -> str:
    if p.finish == "off" or QColor(p.shell).lightness() > 128:
        return rgba(p.line, 0.95)
    return rgba("#ffffff", 0.10 if p.finish == "frosted" else 0.22)


def stylesheet(p: Palette) -> str:
    load_fonts()
    return f"""
        QWidget {{
            color: {p.text}; font-family: "IBM Plex Sans Thai", "Leelawadee UI", "Segoe UI"; font-size: 15px;
        }}
        QWidget#window {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p.shell},stop:0.62 {p.sidebar},stop:1 {p.hero_end}); border: 1px solid {p.line}; }}
        QWidget#titlebar {{ border-bottom: 1px solid {p.line}; }}
        QWidget#sidebar {{ background: {rgba(p.sidebar, {"clear": 0.30, "frosted": 0.88}.get(p.finish, 0.72))}; border-right: 1px solid {rgba(p.line, 0.8)}; }}
        QLabel#wordmark {{ font-size: 15px; font-weight: 600; letter-spacing: 0.4px; }}
        QLabel#wordmarkSub {{ font-size: 12px; color: {p.muted}; }}
        QLabel[section="true"] {{ color: {p.muted}; font-size: 11px; font-weight: 600;
            letter-spacing: 1px; padding: 8px 12px 1px 12px; }}
        QPushButton[nav="true"] {{ text-align: left; padding: 0px 12px; min-height: 30px; max-height: 30px;
            background: transparent; border: 1px solid transparent; border-radius: 11px;
            color: {p.muted}; font-weight: 500; }}
        QPushButton[nav="true"]:hover {{ background: {rgba(p.hover, 0.85)}; color: {p.text}; }}
        QPushButton[nav="true"]:checked, QPushButton[nav="true"][current="true"] {{ color: {p.text};
            background: transparent; }}
        QPushButton[nav="true"]:focus {{ border-color: {p.accent}; }}
        QPushButton[nav="true"][narrow="true"] {{ text-align: center; padding: 0px; }}
        QPushButton[iconButton="true"] {{ padding: 0px; min-height: 0px; border-radius: 10px;
            background: transparent; border: 1px solid transparent; }}
        QPushButton[iconButton="true"]:hover {{ background: {rgba(p.hover, 0.9)}; }}
        QPushButton[iconButton="true"]:focus {{ border-color: {p.accent}; }}
        QPushButton[chip="true"] {{ border-radius: 17px; padding: 7px 15px 7px 11px;
            border: 1px solid {glass_edge(p)}; background: {glass(p)}; }}
        QPushButton[chip="true"]:hover {{ border-color: {rgba(p.accent, 0.55)}; background: {rgba(p.hover, 0.9)}; }}
        QPushButton[quick="true"] {{ border-radius: 13px; padding: 2px 11px; font-size: 12px;
            color: {p.muted}; border: 1px solid {p.line}; background: {rgba(p.hover, 0.55)}; }}
        QPushButton[quick="true"]:hover {{ border-color: {rgba(p.accent, 0.55)}; color: {p.text}; }}
        QPushButton[quick="true"]:checked {{ color: {p.text}; border-color: {rgba(p.accent, 0.7)};
            background: {rgba(p.accent, 0.18)}; }}
        QPushButton[quick="true"][warn="true"] {{ border-color: {rgba(p.danger, 0.7)}; color: {p.danger}; }}
        QPushButton[quick="true"]:disabled {{ color: {rgba(p.muted, 0.5)}; }}
        QPushButton[ask="true"] {{ color: {p.text}; font-weight: 600; border-color: {rgba(p.accent, 0.6)};
            background: {rgba(p.accent, 0.10)}; }}
        QPushButton[ask="true"]:hover {{ background: {rgba(p.accent, 0.22)}; border-color: {p.accent}; }}
        QPushButton[quick="true"]:focus {{ border: 1px solid {p.accent}; }}
        QPushButton[chip="true"]:focus, QPushButton[pill="true"]:focus {{ border: 1px solid {p.accent}; }}
        QListWidget:focus {{ border: 1px solid {p.accent}; border-radius: 12px; }}
        QPushButton[pill="true"] {{ border-radius: 16px; padding: 6px 14px 6px 10px;
            background: {rgba(p.surface, 0.8)}; }}
        QLabel[chipLabel="true"] {{ color: {p.accent}; font-size: 12px; font-weight: 600;
            padding: 4px 10px; border-radius: 12px; background: {rgba(p.accent, 0.10)}; }}
        QLabel[eyebrow="true"] {{ color: {p.accent}; font-size: 14px; font-weight: 600; letter-spacing: 0.3px; }}
        QWidget#assistantBubble {{ border-radius: 18px; border-top-left-radius: 6px;
            border: 1px solid {glass_edge(p)}; background: {glass(p)}; }}
        QWidget#userBubble {{ border-radius: 18px; border-top-right-radius: 6px;
            border: 1px solid {rgba(p.violet, 0.35)}; background: {rgba(p.violet, 0.13 if p.finish == "clear" else 0.22)}; }}
        QLabel[sender="true"] {{ font-size: 12px; font-weight: 600; color: {p.accent}; }}
        QPushButton#closeButton:hover {{ background: #E5484D; }}
        QPushButton#statusCard {{ min-height: 86px; max-height: 86px; padding: 0px;
            border: none; background: transparent; }}
        QWidget#settingsFields {{ background: {p.shell}; }}
        QLabel#islandReplyTitle {{ color: {p.muted}; font-size: 12px; font-weight: 700; }}
        QTextBrowser#islandReplyBody {{ background: transparent; border: 0; font-size: 15px; }}
        QTextBrowser#islandReplyBody QScrollBar:vertical {{ width: 5px; background: transparent; margin: 2px 0px; border: 0; }}
        QTextBrowser#islandReplyBody QScrollBar::handle:vertical {{ background: {rgba(p.muted, 0.45)}; border-radius: 2px; min-height: 18px; }}
        QTextBrowser#islandReplyBody QScrollBar::add-line:vertical, QTextBrowser#islandReplyBody QScrollBar::sub-line:vertical {{ height: 0px; }}
        QTextBrowser#islandReplyBody QScrollBar::add-page:vertical, QTextBrowser#islandReplyBody QScrollBar::sub-page:vertical {{ background: transparent; }}
        QWidget#islandFileBar {{ background: transparent; }}
        QPushButton[qbtn="true"] {{ border: 1px solid transparent; background: transparent; border-radius: 14px;
            padding: 0px; min-height: 0px; color: {p.accent}; font-size: 12px; font-weight: 700; }}
        QPushButton[qbtn="true"]:hover {{ background: {rgba(p.accent, 0.14)}; }}
        QPushButton[qbtn="true"]:checked {{ background: {rgba(p.accent, 0.18)}; border-color: {rgba(p.accent, 0.55)}; }}
        QPushButton[qbtn="true"]:disabled {{ background: transparent; }}
        QPushButton[qbtn="true"]:focus {{ border: 1px solid {p.accent}; }}
        QWidget#islandToolStrip {{ background: {rgba(p.shell, 0.62)};
            border: 1px solid {rgba(p.line, 0.95)}; border-radius: 17px; }}
        QPushButton[answer="true"] {{ text-align: left; padding: 3px 12px; border-radius: 10px; font-size: 13px; }}
        QPushButton#islandModelLink {{ text-align: left; color: {p.muted}; font-size: 12px;
            background: transparent; border: 1px solid transparent; padding: 0px 1px; min-height: 0px; }}
        QPushButton#islandModelLink:hover {{ background: {rgba(p.accent, 0.12)}; border-radius: 7px; }}
        QPushButton#islandModelLink:focus {{ border: 1px solid {p.accent}; border-radius: 7px; }}
        QLineEdit#islandPrompt {{ background: {p.shell}; border-radius: 12px; }}
        QLineEdit#islandPrompt:focus {{ border-color: {p.accent}; }}
        QMenu {{ background: {p.surface}; border: 1px solid {p.line}; padding: 6px; }}
        QMenu::item {{ padding: 7px 24px; }} QMenu::item:selected {{ background: {p.hover}; }}
        QMenu::item:disabled {{ color: {p.muted}; }}
        QPushButton[nav="true"] {{ text-align: left; padding-left: 14px; font-weight: 600; }}
        QPushButton[card="true"] {{ text-align: left; padding: 15px; border-radius: 13px; background: {p.hero_start}; }}
        QPushButton[card="true"]:hover {{ border-color: {p.violet}; }}
        QProgressBar {{ background: {p.line}; color: {p.text}; border: none; border-radius: 4px;
            max-height: 8px; min-height: 8px; }}
        QProgressBar::chunk {{ border-radius: 4px;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {p.accent},stop:1 {p.violet}); }}
        QDialog#voiceOptions QCheckBox::indicator {{ width: 15px; height: 15px;
            border-radius: 4px; border: 1px solid {p.muted}; background: {p.surface}; }}
        QDialog#voiceOptions QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}
        QDialog#voiceOptions QCheckBox:focus {{ color: {p.accent}; }}
        QDialog {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p.shell},stop:1 {p.sidebar}); }}
        QLabel#iconBadge {{ background: {rgba(p.accent, 0.12)}; border-radius: 11px; }}
        QWidget#settingsIndex {{ background: {rgba(p.sidebar, 0.85)}; border-right: 1px solid {rgba(p.line, 0.8)}; }}
        QWidget#settingsCard {{ border: 1px solid {glass_edge(p)}; border-radius: 20px;
            background: {glass(p)}; }}
        QWidget#settingsCard QLabel {{ color: {p.muted}; font-size: 13px; }}
        QWidget#settingsCard QLabel[cardTitle="true"] {{ color: {p.text}; font-size: 16px; font-weight: 600; }}
        QWidget#settingsCard QLabel[note="true"] {{ color: {p.muted}; font-size: 12px; }}
        QWidget#dialogFooter {{ border-top: 1px solid {rgba(p.line, 0.8)}; background: {rgba(p.sidebar, 0.6)}; }}
        QWidget#meterCard {{ border: 1px solid {glass_edge(p)}; border-radius: 20px;
            background: {glass(p)}; }}
        QLabel[metric="true"] {{ font-size: 28px; font-weight: 600; color: {p.text}; }}
        QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {p.line}; }}
        QSlider::sub-page:horizontal {{ border-radius: 3px;
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {p.accent},stop:1 {p.violet}); }}
        QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -6px 0; border-radius: 9px;
            background: {p.text}; border: 2px solid {p.accent}; }}
        QSlider:focus {{ outline: none; }}
        QSpinBox {{ background: {p.surface}; border: 1px solid {p.line}; border-radius: 10px; padding: 7px 10px; }}
        QSpinBox:focus {{ border-color: {p.accent}; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}
        QDialog QListWidget {{ background: {rgba(p.surface, 0.7)}; border: 1px solid {p.line}; border-radius: 14px; padding: 6px; }}
        QDialog QListWidget::item {{ padding: 9px 10px; border-radius: 9px; }}
        QDialog QListWidget::item:selected {{ background: {rgba(p.accent, 0.16)}; color: {p.text}; }}
        QLabel[muted="true"] {{ color: {p.muted}; }}
        QLabel[bigNumber="true"][medium="true"] {{ font-size: 34px; }}
        QLabel[usageLine="true"] {{ color: {p.muted}; font-size: 11px; }}
        QLabel[bigNumber="true"] {{ color: {p.text}; font-size: 50px; font-weight: 700; }}
        QLabel[deltaChip="true"] {{ color: {p.accent}; font-size: 12px; font-weight: 600;
            background: {rgba(p.accent, 0.12)}; border: 1px solid {rgba(p.accent, 0.35)};
            border-radius: 11px; padding: 3px 11px; }}
        QWidget#settingsCard QLabel[strong="true"] {{ color: {p.text}; font-size: 13px; font-weight: 500; }}
        QPushButton[segment="true"] {{ border: 1px solid {p.line}; background: {rgba(p.surface, 0.6)};
            color: {p.muted}; padding: 6px 16px; border-radius: 15px; font-weight: 600; }}
        QPushButton[segment="true"]:hover {{ color: {p.text}; border-color: {rgba(p.accent, 0.5)}; }}
        QPushButton[segment="true"]:checked {{ background: {rgba(p.accent, 0.18)};
            border-color: {p.accent}; color: {p.accent}; }}
        QLabel[accent="true"] {{ color: {p.accent}; }}
        QLabel[heading="true"] {{ font-size: 22px; font-weight: 600; }}
        QLabel[brand="true"] {{ font-family: "Segoe UI"; font-weight: 700; letter-spacing: 2px; }}
        QLabel[heroTitle="true"] {{ font-size: 38px; font-weight: 600; }}
        QLabel[problem="true"] {{ color: {p.danger}; }}
        QPushButton, QLineEdit, QComboBox {{
            background: {glass(p)}; border: 1px solid {glass_edge(p)}; border-radius: 12px;
            padding: 8px 12px; min-height: 20px;
        }}
        QComboBox::drop-down {{ border: 0; width: 24px; }}
        QComboBoxPrivateContainer {{ background: transparent; border: none; }}
        QComboBox QAbstractItemView {{
            background: {p.surface}; color: {p.text}; border: 1px solid {rgba(p.accent, 0.45)};
            border-radius: 14px; padding: 6px; outline: 0; selection-background-color: transparent;
        }}
        QComboBox QAbstractItemView::item {{
            min-height: 30px; padding: 4px 12px; border-radius: 9px; margin: 1px 0;
        }}
        QComboBox QAbstractItemView::item:hover {{ background: {rgba(p.hover, 0.95)}; }}
        QComboBox QAbstractItemView::item:selected {{
            background: {rgba(p.accent, 0.2)}; color: {p.text}; font-weight: 600;
        }}
        QComboBox QLineEdit {{ background: transparent; border: none; }}
        QPushButton:checked {{ color: {p.violet}; background: {p.hero_start}; border-color: {p.violet}; }}
        QPushButton:pressed {{ border-color: {p.accent}; }}
        QPushButton:hover {{ background: {p.hover}; }}
        QPushButton:focus, QLineEdit:focus, QComboBox:focus {{ border-color: {p.accent}; }}
        QPushButton:disabled {{ color: {p.muted}; background: {p.sidebar}; }}
        QPushButton[primary="true"]:enabled {{
            background: {p.accent}; color: {p.ink}; font-weight: 700; border-color: {p.accent};
        }}
        QPushButton[primary="true"]:hover:enabled {{ background: {p.accent_hover}; }}
        QPushButton[flat="true"] {{ background: transparent; border-color: transparent; }}
        QPushButton[flat="true"]:hover {{ background: {p.hover}; }}
        QPushButton[flat="true"]:focus {{ border-color: {p.accent}; }}
        QPushButton#islandHeader {{ text-align: left; padding: 0px 1px;
            background: transparent; font-weight: 600; min-height: 0px; }}
        QPushButton#islandHeader[centered="true"] {{ text-align: center; padding: 0px 46px 0px 46px; }}
        QPushButton#islandMic {{ background: {rgba(p.accent, 0.10)}; border-color: {rgba(p.accent, 0.27)};
            border-radius: 16px; padding: 0px; min-height: 0px; }}
        QPushButton#islandMic:hover:enabled {{ background: {rgba(p.accent, 0.19)}; }}
        QPushButton#islandMic:focus {{ border-color: {p.accent}; }}
        QPushButton#islandHeader:focus, QPushButton#islandHeader:hover, QPushButton#islandHeader:pressed {{ border-color: transparent; background: transparent; }}
        QPushButton#islandHeader[centered="false"]:focus {{ border-color: {p.accent}; border-radius: 7px; }}
        QPushButton#islandBud {{ border-radius: 13px; padding: 0px; min-height: 0px;
            background: transparent; border: 1px solid transparent; }}
        QPushButton#islandBud:hover {{ background: {p.hover}; }}
        QPushButton#islandBud:focus {{ border-color: {p.accent}; }}
        QPushButton[chrome="true"] {{ border-radius: 0; padding: 0; font-family: "Segoe UI"; }}
        QTextEdit#composer {{ background: transparent; border: none; padding: 5px 6px; }}
        QWidget#composeCard {{ background: {glass(p)}; border: 1px solid {glass_edge(p)}; border-radius: 24px; }}
        QWidget#composeCard[focused="true"] {{ border-color: {p.accent}; }}
        QTabWidget::pane {{ border: none; border-top: 1px solid {p.line}; }}
        QTabBar::tab {{ background: transparent; color: {p.muted}; border: none;
            border-bottom: 3px solid transparent; padding: 10px 22px; font-weight: 600; }}
        QTabBar::tab:hover {{ color: {p.text}; background: {p.hover}; }}
        QTabBar::tab:selected {{ color: {p.text}; border-bottom-color: {p.accent}; }}
        QTabBar::tab:focus {{ background: {p.surface}; }}
        QFrame#card {{ background: {p.surface}; border: 1px solid {p.line}; border-radius: 12px; }}
        QListWidget, QScrollArea, QWidget#feed {{ background: transparent; border: none; }}
        QListWidget::item {{ padding: 8px; margin-bottom: 2px; border-radius: 7px; }}
        QListWidget::item:selected, QListWidget::item:hover {{ background: {p.hover}; color: {p.text}; }}
        QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {p.line}; border-radius: 3px; min-height: 24px; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
        QTextBrowser {{ border: 0; background: transparent; }}
        QPushButton[primary="true"]:focus {{ border: 2px solid {p.text}; }}
        QSlider::handle:horizontal:focus {{ background: {p.accent}; border: 3px solid {p.text}; }}
    """
