from pathlib import Path
from .tokens import palette
from .typography import faces


def sheet(dark: bool) -> str:
    """Editorial Minimalist open-canvas stylesheet (Anti-AI-Slop guidelines)."""
    arrow = Path(__file__).with_name("chevron.svg").as_posix()
    arrow_up = Path(__file__).with_name("chevron-up.svg").as_posix()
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
    QWidget#panel,QWidget#card,QWidget#homeCard,QWidget#drawing {{background:transparent;border:none;border-radius:0px}}
    QMenu,QListWidget {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:4px}}
    QWidget#rail {{background:{t["surface_alt"]};border:none;border-right:1px solid {t["border"]};border-radius:0px}}
    QWidget#sidePane {{background:transparent;border:none;border-left:1px solid {t["border"]};border-radius:0px}}
    QWidget#aspherePane {{background:{t["surface_alt"]};border:none;border-right:1px solid {t["border"]};border-radius:0px}}
    QWidget#formulaCard {{background:{t["surface_alt"]};border:1px solid {t["border"]};border-radius:3px}}
    QWidget#homeRow {{background:transparent;border:none;border-bottom:1px solid {t["border"]};border-radius:0px}}
    QWidget#contextBanner {{background:{t["surface_alt"]};border:1px solid {t["border"]};border-radius:3px}}
    QWidget#summaryRule {{background:transparent;border:none;border-top:1px solid {t["border"]};border-bottom:1px solid {t["border"]};border-radius:0px}}
    QFrame#divider {{background:{t["border"]};max-height:1px;min-height:1px;border:none;margin:6px 0}}
    QFrame#vdivider {{background:{t["border"]};max-width:1px;min-width:1px;border:none;margin:0}}
    QLabel {{background:transparent;border:none}}
    QLabel#title {{font:600 21px "{body}";color:{t["ink"]};padding:2px 0 4px 0}}
    QLabel#brand {{font:700 20px "{number}";color:{t["ink"]};padding:2px 0}}
    QLabel#sub {{color:{t["ink_muted"]};font-size:13px}}
    QLabel#head {{color:{t["ink"]};font:600 15px "{body}";padding:2px 0}}
    QLabel#group {{color:{t["ink_muted"]};font:600 13px "{body}";padding:4px 0 4px 0}}
    QLabel#badgeWarn {{color:{t["warn"]};background:{t["surface_alt"]};border:1px solid {t["warn"]};border-radius:3px;padding:1px 6px;font-size:12px}}
    QWidget#readout {{background:transparent;border:none;border-bottom:1px solid {t["border"]};border-radius:0px}}
    QLabel#reading {{color:{t["primary"]};font:600 20px "{body}"}}
    QLabel#caption {{color:{t["ink_muted"]};font:600 12px "{body}"}}
    QLabel#error {{color:{t["danger"]};background:{t["danger_soft"]};border:1px solid {t["danger"]};border-radius:3px;padding:4px 8px;font-size:13px}}
    QLabel#fieldError {{color:{t["danger"]};background:transparent;border:none;font-size:12px;padding:0 2px}}
    QPushButton,QComboBox,QLineEdit,QKeySequenceEdit {{
        background:{t["surface"]};border:1px solid {t["border_strong"]};padding:5px 8px;min-height:22px;border-radius:4px
    }}
    QSpinBox,QDoubleSpinBox {{
        background:{t["surface"]};border:1px solid {t["border_strong"]};
        padding:4px 22px 4px 8px;min-height:22px;border-radius:4px
    }}
    QSpinBox::up-button,QDoubleSpinBox::up-button {{
        subcontrol-origin:border;subcontrol-position:top right;width:20px;
        border:none;border-left:1px solid {t["border"]};border-bottom:1px solid {t["border"]};
        background:transparent;border-top-right-radius:3px
    }}
    QSpinBox::down-button,QDoubleSpinBox::down-button {{
        subcontrol-origin:border;subcontrol-position:bottom right;width:20px;
        border:none;border-left:1px solid {t["border"]};
        background:transparent;border-bottom-right-radius:3px
    }}
    QSpinBox::up-button:hover,QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover,QDoubleSpinBox::down-button:hover {{
        background:{t["surface_tint"]}
    }}
    QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {{image:url("{arrow_up}");width:8px;height:5px}}
    QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {{image:url("{arrow}");width:8px;height:5px}}
    QComboBox#unit {{font:13px "{number}";padding-left:6px;background:{t["surface"]};border:1px solid {t["border"]};border-radius:3px}}
    QComboBox::drop-down {{border:none;width:22px}}
    QComboBox::down-arrow {{image:url("{arrow}");width:10px;height:7px}}
    QComboBox {{padding-right:10px}}
    QComboBox[output="true"] {{background:{t["surface_alt"]};border-color:{t["border"]};color:{t["ink_muted"]}}}
    QComboBox[output="true"]::down-arrow {{width:9px;height:6px}}
    QLineEdit {{
        background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border_strong"]};
        border-radius:4px;padding:4px 8px;min-height:22px;
        selection-background-color:{solid_primary};selection-color:#FFFFFF
    }}
    QLineEdit[known="false"],QLineEdit[readOnly="true"][known="false"] {{
        color:{t["ink"]};background:{t["surface_alt"]};border:1px solid {t["border"]}
    }}
    QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QKeySequenceEdit:focus,QPushButton:focus {{
        border:1px solid {t["primary"]}
    }}
    QComboBox:hover {{border-color:{t["primary"]}}}
    QLineEdit[bad="true"] {{border:1px solid {t["danger"]};background:{t["danger_soft"]}}}
    QPushButton {{border:1px solid transparent;background:transparent;color:{t["ink_muted"]};border-radius:4px}}
    QPushButton:hover {{background:{t["surface_tint"]};color:{t["primary"]};border-color:transparent}}
    QPushButton#nav {{
        text-align:left;border:none;
        padding:7px 12px;border-radius:4px;color:{t["ink_muted"]}
    }}
    QPushButton#nav:hover {{background:{t["surface_tint"]};color:{t["ink"]}}}
    QPushButton#nav:checked {{
        background:{t["primary_soft"]};color:{t["primary"]};font-weight:600
    }}
    QPushButton#tab,QPushButton#active {{
        border-radius:0;border:none;border-bottom:2px solid transparent;
        padding:6px 12px;background:transparent;color:{t["ink_muted"]}
    }}
    QPushButton#tab:hover {{
        color:{t["ink"]};border-bottom:2px solid {t["border_strong"]}
    }}
    QPushButton#active {{
        background:transparent;border-bottom:2px solid {t["primary"]};
        color:{t["primary"]};font-weight:600
    }}
    QPushButton#segBtn {{
        border:1px solid {t["border"]};border-radius:3px;
        padding:4px 10px;min-height:18px;font-size:13px;
        background:transparent;color:{t["ink_muted"]}
    }}
    QPushButton#segBtn:hover {{color:{t["ink"]};border-color:{t["border_strong"]}}}
    QPushButton#segBtn:checked {{
        background:{t["primary_soft"]};color:{t["primary"]};
        border-color:{t["primary"]};font-weight:600
    }}
    QPushButton#choice,QPushButton#option {{
        background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border_strong"]};
        border-radius:4px;padding:5px 8px;min-height:22px
    }}
    QPushButton#choice:hover,QPushButton#option:hover,QPushButton#option:focus {{
        background:{t["surface_tint"]};border-color:{t["primary"]};color:{t["primary"]}
    }}
    QPushButton#choice:checked {{
        background:{solid_primary};border-color:{solid_primary};color:{solid_fg};font-weight:600
    }}
    QPushButton#modelBtn {{
        background:transparent;color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:3px;padding:3px 9px;min-height:19px;font-size:13px
    }}
    QPushButton#modelBtn:hover {{
        color:{t["ink"]};border-color:{t["primary"]}
    }}
    QPushButton#modelBtn:checked {{
        background:{t["primary_soft"]};color:{t["primary"]};border-color:{t["primary"]};font-weight:600
    }}
    QPushButton#preset {{
        background:{t["surface_alt"]};color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:3px;padding:2px 7px;min-height:18px;font-size:12px
    }}
    QPushButton#preset:hover {{
        background:{t["primary_soft"]};border-color:{t["primary"]};color:{t["primary"]}
    }}
    QPushButton#inlineAction {{
        background:transparent;color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:3px;padding:2px 6px;min-height:18px;font-size:12px
    }}
    QPushButton#inlineAction:hover {{
        color:{t["primary"]};border-color:{t["primary"]};background:{t["primary_soft"]}
    }}
    QPushButton#jumpBtn {{
        background:{t["surface_alt"]};color:{t["ink_muted"]};border:1px solid {t["border"]};
        border-radius:4px;padding:4px 10px;min-height:20px;font-size:13px;text-align:left
    }}
    QPushButton#jumpBtn:hover {{
        border-color:{t["primary"]};color:{t["ink"]}
    }}
    QPushButton#copy {{
        color:{t["primary"]};background:transparent;border:1px solid transparent;
        border-radius:3px;padding:3px 7px
    }}
    QPushButton#copy:hover {{background:{t["surface_tint"]};border-color:{t["border"]}}}
    QPushButton#copied,QPushButton#primary[copied="true"] {{
        background:{t["success_soft"]};color:{t["success"]};
        border:1px solid {t["success"]};font-weight:600
    }}
    QPushButton#primary {{
        background:{solid_primary};color:{solid_fg};border:1px solid transparent;
        padding:5px 14px;border-radius:4px;font-weight:600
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
    QMenu {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:4px}}
    QMenu::item {{padding:6px 16px;border-radius:2px}}
    QMenu::item:selected {{background:{t["primary_soft"]};color:{t["primary"]}}}
    QToolTip {{background:{t["surface"]};color:{t["ink"]};border:1px solid {t["border"]};padding:4px 6px}}
    """
