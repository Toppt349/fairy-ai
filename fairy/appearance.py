from dataclasses import dataclass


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


DARK = Palette(
    "#0e1220",
    "#101626",
    "#171f33",
    "#202b45",
    "#29354e",
    "#f1f5ff",
    "#a3b0c9",
    "#72e9fb",
    "#9ff1ff",
    "#07171f",
    "#ff919b",
    "#151d36",
    "#1b2848",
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
)


def stylesheet(p: Palette) -> str:
    return f"""
        QWidget {{
            color: {p.text}; font-family: "Leelawadee UI", "Segoe UI"; font-size: 14px;
        }}
        QWidget#window {{ background: {p.shell}; border: 1px solid {p.line}; }}
        QWidget#titlebar {{ border-bottom: 1px solid {p.line}; }}
        QWidget#sidebar {{ background: {p.sidebar}; border-right: 1px solid {p.line}; }}
        QDialog {{ background: {p.shell}; }}
        QLabel[muted="true"] {{ color: {p.muted}; }}
        QLabel[accent="true"] {{ color: {p.accent}; }}
        QLabel[heading="true"] {{ font-size: 22px; font-weight: 700; }}
        QLabel[brand="true"] {{ font-family: "Segoe UI"; font-weight: 700; letter-spacing: 2px; }}
        QLabel[heroTitle="true"] {{ font-size: 43px; font-weight: 700; }}
        QLabel[problem="true"] {{ color: {p.danger}; }}
        QPushButton, QLineEdit, QComboBox {{
            background: {p.surface}; border: 1px solid {p.line}; border-radius: 10px;
            padding: 8px 12px; min-height: 20px;
        }}
        QComboBox::drop-down {{ border: 0; width: 24px; }}
        QComboBox QAbstractItemView {{
            background: {p.surface}; selection-background-color: {p.hover}; color: {p.text};
        }}
        QComboBox QLineEdit {{ background: transparent; border: none; }}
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
        QPushButton[chrome="true"] {{ border-radius: 0; padding: 0; font-family: "Segoe UI"; }}
        QTextEdit#composer {{ background: transparent; border: none; padding: 5px 6px; }}
        QWidget#composeCard {{ background: {p.surface}; border: 1px solid {p.line}; border-radius: 17px; }}
        QWidget#composeCard[focused="true"] {{ border-color: {p.accent}; }}
        QListWidget, QScrollArea, QWidget#feed {{ background: transparent; border: none; }}
        QListWidget::item {{ padding: 8px; margin-bottom: 2px; border-radius: 7px; }}
        QListWidget::item:selected, QListWidget::item:hover {{ background: {p.hover}; color: {p.text}; }}
        QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {p.line}; border-radius: 3px; min-height: 24px; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
        QTextBrowser {{ border: 0; background: transparent; }}
    """
