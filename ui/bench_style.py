from pathlib import Path
from .tokens import palette
from .typography import faces


def sheet(dark: bool) -> str:
    """UI/UX Pro Max Swiss Minimalist Precision Workbench stylesheet."""
    arrow = Path(__file__).with_name("chevron.svg").as_posix()
    body, number = faces()
    t = palette(dark)
    solid_primary = t["primary_hover"] if dark else t["primary"]
    solid_hover = t["primary"] if dark else t["primary_hover"]
    solid_fg = "#FFFFFF"
    return f"""
    QWidget {{font:14px "{body}";color:{t["ink"]};}}
    QMainWindow,QDialog,QWidget#base,QWidget#scrollBody {{background:{t["canvas"]};border:none}}
    QScrollArea {{background:transparent;border:none}}
    QScrollArea > QWidget > QWidget {{background:transparent}}
    QWidget#panel,QMenu,QListWidget {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:10px}}
    QWidget#card,QWidget#homeCard {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:10px}}
    QWidget#drawing {{background:{t["canvas"]};border:none}}
    QWidget#rail {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:12px}}
    QWidget#formulaCard {{background:{t["surface_alt"]};border:1px solid {t["border"]};border-radius:8px}}
    QFrame#divider {{background:{t["border"]};max-height:1px;min-height:1px;border:none;margin:3px 4px}}
    QLabel {{background:transparent;border:none}}
    QLabel#title {{font:600 22px "{body}";color:{t["ink"]};padding:2px 0 4px 2px}}
    QLabel#brand {{font:700 21px "{number}";color:{t["ink"]};padding:2px 0}}
    QLabel#sub {{color:{t["ink_muted"]};font-size:13px}}
    QLabel#head {{color:{t["ink"]};font:600 15px "{body}";padding:2px 0}}
    QLabel#group {{color:{t["ink"]};font:600 14px "{body}";padding:2px 0 4px 0}}
    QWidget#readout {{background:{t["surface_tint"]};border:1px solid {t["border"]};border-left:3px solid {t["primary"]};border-radius:10px}}
    QLabel#reading {{color:{t["primary"]};font:600 19px "{body}"}}
    QLabel#caption {{color:{t["ink_muted"]};font:600 13px "{body}"}}
    QLabel#error {{color:{t["danger"]};background:{t["danger_soft"]};border:1px solid {t["danger"]};border-radius:7px;padding:5px 9px;font-size:13px}}
    QLabel#fieldError {{color:{t["danger"]};background:transparent;border:none;font-size:12px;padding:0 4px}}
    QPushButton,QComboBox,QSpinBox,QLineEdit,QKeySequenceEdit {{
        background:{t["surface"]};border:1px solid {t["border_strong"]};padding:5px 8px;min-height:22px;border-radius:7px
    }}
    QComboBox#unit {{font:14px "{number}";padding-left:6px;background:{t["surface"]};border:1px solid {t["border"]}}}
    QComboBox::drop-down {{border:none;width:24px}}
    QComboBox::down-arrow {{image:url("{arrow}");width:10px;height:7px}}
    QComboBox {{padding-right:10px}}
    QComboBox[output="true"] {{background:{t["surface_alt"]};border-color:{t["border"]};color:{t["ink_muted"]}}}
    QComboBox[output="true"]::down-arrow {{width:9px;height:6px}}
    QLineEdit {{
        background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border_strong"]};
        border-radius:7px;padding:5px 8px;min-height:22px;
        selection-background-color:{solid_primary};selection-color:#FFFFFF
    }}
    QLineEdit[known="false"],QLineEdit[readOnly="true"][known="false"] {{
        color:{t["ink"]};background:{t["surface_alt"]};border:1px solid {t["border"]}
    }}
    QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QKeySequenceEdit:focus,QPushButton:focus {{
        border:2px solid {t["primary"]}
    }}
    QComboBox:hover {{border-color:{t["primary"]}}}
    QLineEdit[bad="true"] {{border:2px solid {t["danger"]};background:{t["danger_soft"]}}}
    QPushButton {{border:1px solid transparent;background:transparent;color:{t["ink_muted"]};border-radius:7px}}
    QPushButton:hover {{background:{t["surface_tint"]};color:{t["primary"]};border-color:{t["border"]}}}
    QPushButton#nav {{
        text-align:left;border:none;border-left:3px solid transparent;
        padding:8px 10px;border-radius:8px;color:{t["ink_muted"]}
    }}
    QPushButton#nav:hover {{background:{t["surface_tint"]};color:{t["primary"]};border-color:transparent}}
    QPushButton#nav:checked {{
        background:{t["primary_soft"]};color:{t["primary"]};
        border-left:3px solid {t["primary"]};font-weight:600
    }}
    QPushButton#tab,QPushButton#active {{
        border-radius:0;border:none;border-bottom:2px solid transparent;
        padding:6px 12px;background:transparent;color:{t["ink_muted"]}
    }}
    QPushButton#tab:hover {{
        background:{t["surface_tint"]};color:{t["primary"]};
        border-top-left-radius:6px;border-top-right-radius:6px
    }}
    QPushButton#active {{
        background:transparent;border-bottom:2px solid {t["primary"]};
        color:{t["primary"]};font-weight:600
    }}
    QPushButton#choice,QPushButton#option {{
        background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border_strong"]};
        border-radius:8px;padding:6px 8px;min-height:22px
    }}
    QPushButton#choice:hover,QPushButton#option:hover,QPushButton#option:focus {{
        background:{t["surface_tint"]};border-color:{t["primary"]};color:{t["primary"]}
    }}
    QPushButton#choice:checked {{
        background:{solid_primary};border-color:{solid_primary};color:{solid_fg};font-weight:600
    }}
    QPushButton#modelBtn {{
        background:{t["surface_alt"]};color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:7px;padding:4px 9px;min-height:20px;font-size:13px
    }}
    QPushButton#modelBtn:hover {{
        background:{t["surface_tint"]};color:{t["primary"]};border-color:{t["primary"]}
    }}
    QPushButton#modelBtn:checked {{
        background:{t["primary_soft"]};color:{t["primary"]};border-color:{t["primary"]};font-weight:600
    }}
    QPushButton#preset {{
        background:{t["surface_alt"]};color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:13px;padding:3px 7px;min-height:18px;font-size:13px
    }}
    QPushButton#preset:hover {{
        background:{t["primary_soft"]};border-color:{t["primary"]};color:{t["primary"]}
    }}
    QPushButton#copy {{
        color:{t["primary"]};background:transparent;border:1px solid transparent;
        border-radius:6px;padding:4px 8px
    }}
    QPushButton#copy:hover {{background:{t["primary_soft"]};border-color:{t["border"]}}}
    QPushButton#copied,QPushButton#primary[copied="true"] {{
        background:{t["success_soft"]};color:{t["success"]};
        border:1px solid {t["success"]};font-weight:600
    }}
    QPushButton#primary {{
        background:{solid_primary};color:{solid_fg};border:1px solid transparent;
        padding:6px 14px;border-radius:8px;font-weight:600
    }}
    QPushButton#primary:hover {{background:{solid_hover};color:{solid_fg}}}
    QPushButton#primary:disabled {{
        background:{t["surface_alt"]};color:{t["ink_subtle"]};border:1px solid {t["border"]}
    }}
    QPushButton:disabled,QPushButton#copy:disabled {{color:{t["ink_subtle"]}}}
    QScrollBar:vertical {{background:transparent;width:6px;margin:2px 0}}
    QScrollBar::handle:vertical {{background:{t["border_strong"]};min-height:24px;border-radius:3px}}
    QScrollBar::handle:vertical:hover {{background:{t["ink_subtle"]}}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0}}
    QComboBox QAbstractItemView {{
        background:{t["surface"]};border:1px solid {t["border"]};
        selection-background-color:{solid_primary};selection-color:#FFFFFF
    }}
    QListWidget::item {{padding:10px;border-bottom:1px solid {t["border"]}}}
    QListWidget::item:selected {{background:{t["primary_soft"]};color:{t["primary"]}}}
    QMenu {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:8px}}
    QMenu::item {{padding:7px 18px;border-radius:4px}}
    QMenu::item:selected {{background:{t["primary_soft"]};color:{t["primary"]}}}
    QToolTip {{background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border"]};padding:4px 6px}}
    """
