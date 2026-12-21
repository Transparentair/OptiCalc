from .tokens import palette


def theme(dark: bool) -> str:
    """为 Qt 基础控件生成浅色或深色主题。"""
    t = palette(dark)
    solid = t["primary_hover"] if dark else t["primary"]
    return f"""
    QWidget {{font: 10pt "Microsoft YaHei UI"; color:{t["ink"]};}}
    QMainWindow,QDialog,QWidget#base,QWidget#scrollBody,QScrollArea {{background:{t["canvas"]}; border:0;}}
    QFrame#panel,QWidget#panel,QWidget#card,QWidget#homeCard,QMenu,QListWidget {{background:{t["surface"]};border:1px solid {t["border"]};border-radius:8px}}
    QWidget#formulaCard {{background:{t["surface_alt"]};border:1px solid {t["border"]};border-radius:6px}}
    QLabel {{background:transparent;border:none;}}
    QLabel#title {{font-size:16pt;font-weight:700;}}
    QLabel#brand {{font: bold 19pt "Segoe UI";color:{t["primary"]};}}
    QLabel#sub {{color:{t["ink_muted"]};font-size:9pt;}}
    QLabel#head {{font-weight:bold;color:{t["primary"]};}}
    QLabel#error {{color:{t["danger"]};background:{t["danger_soft"]};border:1px solid {t["danger"]};border-radius:5px;padding:4px 6px;font-size:9pt;}}
    QLabel#fieldError {{color:{t["danger"]};font-size:9pt;}}
    QPushButton,QComboBox,QSpinBox,QLineEdit,QKeySequenceEdit {{background:{t["surface"]}; border:1px solid {t["border_strong"]};border-radius:5px;padding:5px 8px;min-height:20px;}}
    QLineEdit {{selection-background-color:{solid};selection-color:#FFFFFF;}}
    QLineEdit[known="false"] {{color:{t["ink"]}; background:{t["surface_alt"]};border-color:{t["border"]};}}
    QLineEdit:focus,QPushButton:focus,QComboBox:focus {{border:2px solid {t["primary"]};}}
    QPushButton:hover,QComboBox:hover {{border-color:{t["primary"]};}}
    QLineEdit[bad="true"] {{border:2px solid {t["danger"]};background:{t["danger_soft"]};}}
    QPushButton#nav {{text-align:left;border:none;border-left:3px solid transparent;padding:7px 12px;color:{t["ink_muted"]};}}
    QPushButton#nav:checked {{color:{t["primary"]};background:{t["primary_soft"]};border-left:3px solid {t["primary"]};font-weight:600;}}
    QPushButton:hover,QMenu::item:selected,QListWidget::item:selected {{color:{t["primary"]};background:{t["surface_tint"]};}}
    QPushButton#primary {{background:{solid};color:white;border-color:{solid};}}
    QPushButton#primary:hover {{background:{t["primary"] if dark else t["primary_hover"]};}}
    QPushButton#copied,QPushButton#primary[copied="true"] {{background:{t["success_soft"]};color:{t["success"]};border-color:{t["success"]};}}
    QScrollBar:vertical {{background:transparent;width:8px;}}
    QScrollBar::handle:vertical {{background:{t["border_strong"]};min-height:24px;border-radius:4px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QComboBox QAbstractItemView {{background:{t["surface"]};selection-background-color:{solid};selection-color:#FFFFFF;}}
    QListWidget::item {{padding:10px;border-bottom:1px solid {t["border"]};}}
    QMenu::item {{padding:7px 18px;}}
    QToolTip {{background:{t["surface"]};color:{t["ink"]};}}
    """
