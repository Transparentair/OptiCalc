from .tokens import palette
from .typography import faces


def theme(dark: bool) -> str:
    """为 Qt 基础控件生成浅色或深色开放画布主题。"""
    t = palette(dark)
    body, number = faces()
    solid = t["primary_hover"] if dark else t["primary"]
    return f"""
    QWidget {{font: 14px "{body}"; color:{t["ink"]};}}
    QMainWindow,QDialog,QWidget#base,QWidget#scrollBody,QScrollArea {{background:{t["canvas"]}; border:0;}}
    QFrame#panel,QWidget#panel,QWidget#card,QWidget#homeCard {{background:transparent;border:none;border-radius:0px}}
    QMenu,QListWidget {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:4px}}
    QWidget#formulaCard {{background:{t["surface_alt"]};border:1px solid {t["border"]};border-radius:3px}}
    QLabel {{background:transparent;border:none;}}
    QLabel#title {{font-size:20px;font-weight:600;}}
    QLabel#brand {{font:700 20px "{number}";color:{t["ink"]};}}
    QLabel#sub {{color:{t["ink_muted"]};font-size:13px;}}
    QLabel#head {{font-weight:600;color:{t["ink"]};}}
    QLabel#error {{color:{t["danger"]};background:{t["danger_soft"]};border:1px solid {t["danger"]};border-radius:3px;padding:4px 6px;font-size:13px;}}
    QLabel#fieldError {{color:{t["danger"]};font-size:12px;}}
    QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit,QKeySequenceEdit {{background:{t["surface"]}; border:1px solid {t["border_strong"]};border-radius:4px;padding:5px 8px;min-height:20px;}}
    QLineEdit {{selection-background-color:{solid};selection-color:#FFFFFF;}}
    QLineEdit[known="false"] {{color:{t["ink"]}; background:{t["surface_alt"]};border-color:{t["border"]};}}
    QLineEdit:focus,QPushButton:focus,QComboBox:focus {{border:1px solid {t["primary"]};}}
    QPushButton:hover,QComboBox:hover {{border-color:{t["primary"]};}}
    QLineEdit[bad="true"] {{border:1px solid {t["danger"]};background:{t["danger_soft"]};}}
    QPushButton#nav {{text-align:left;border:none;padding:7px 12px;border-radius:4px;color:{t["ink_muted"]};}}
    QPushButton#nav:checked {{color:{t["primary"]};background:{t["primary_soft"]};font-weight:600;}}
    QPushButton:hover,QMenu::item:selected,QListWidget::item:selected {{color:{t["primary"]};background:{t["surface_tint"]};}}
    QPushButton#primary {{background:{solid};color:white;border-color:{solid};}}
    QPushButton#primary:hover {{background:{t["primary"] if dark else t["primary_hover"]};}}
    QPushButton#copied,QPushButton#primary[copied="true"] {{background:{t["success_soft"]};color:{t["success"]};border-color:{t["success"]};}}
    QScrollBar:vertical {{background:transparent;width:6px;}}
    QScrollBar::handle:vertical {{background:{t["border_strong"]};min-height:24px;border-radius:3px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QComboBox QAbstractItemView {{background:{t["surface"]};selection-background-color:{solid};selection-color:#FFFFFF;}}
    QListWidget::item {{padding:10px;border-bottom:1px solid {t["border"]};}}
    QMenu::item {{padding:7px 18px;}}
    QToolTip {{background:{t["surface"]};color:{t["ink"]};}}
    """
