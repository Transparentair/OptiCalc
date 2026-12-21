from pathlib import Path
from .typography import faces


def sheet(dark):
    arrow = Path(__file__).with_name("chevron.svg").as_posix()
    body, number = faces()
    bg, paper, ink, sub, line, accent, soft, pale = (
        ("#191c20","#22262b","#ecf0f5","#b5bfcb","#39414b","#a2c5ff","#263d60","#292f38")
        if dark else
        ("#f5f7fa","#ffffff","#20242c","#596579","#e2e7ee","#1559c5","#e6efff","#f4f7fc")
    )
    choice, outline, checked = (
        ("#303c4a", "#576a82", "#9bc3ff") if dark
        else ("#f0f4fa", "#cdd8e7", "#1b5bc0")
    )
    return f"""
    QWidget {{font:14px "{body}";color:{ink};}}
    QMainWindow,QDialog,QWidget#base,QScrollArea {{background:{paper};border:none}}
    QWidget#panel,QWidget#drawing,QMenu,QListWidget {{background:{paper};border:0}}
    QWidget#drawing {{border-left:1px solid {line}}}
    QWidget#rail {{background:{bg};border-radius:14px}}
    QLabel {{background:transparent;border:none}}
    QLabel#title {{font:600 24px "{body}";padding:4px 0 8px 5px}}
    QLabel#brand {{font:600 24px "{number}";color:{ink};padding:4px 0 2px 4px}}
    QLabel#sub {{color:{sub};font-size:14px}}
    QLabel#head,QLabel#group {{color:{ink};font:500 16px "{body}";padding:6px 0}}
    QWidget#readout {{background:{pale};border-radius:12px}}
    QLabel#reading {{color:{accent};font:500 19px "{body}"}}
    QLabel#caption {{color:{sub};font:500 14px "{body}"}}
    QLabel#error {{color:{"#ffaea4" if dark else "#b3261e"}}}
    QPushButton,QComboBox,QSpinBox,QLineEdit,QKeySequenceEdit {{background:{paper};border:1px solid {line};padding:5px 8px;min-height:22px;border-radius:7px}}
    QComboBox#unit {{font:15px "{number}";padding-left:6px}}
    QComboBox::drop-down {{border:none;width:25px}}
    QComboBox::down-arrow {{image:url("{arrow}");width:10px;height:7px}}
    QComboBox {{padding-right:10px}}
    QComboBox[output="true"]::down-arrow {{width:9px;height:6px}}
    QPushButton {{border:1px solid transparent;background:transparent;color:{sub}}}
    QLineEdit {{font:16px "{body}";background:{paper};selection-background-color:#2966c5;selection-color:white}}
    QLineEdit[known="false"] {{color:{ink};background:{pale};border-color:transparent}}
    QLineEdit[readOnly="true"][known="false"] {{background:transparent}}
    QComboBox[output="true"] {{border-color:transparent;color:{sub}}}
    QLineEdit:focus,QComboBox:focus,QComboBox:hover,QPushButton:focus {{border:1px solid {accent}}}
    QLineEdit[bad="true"] {{border-color:#c54132}}
    QPushButton#nav {{text-align:left;border:none;padding:10px 10px;border-radius:10px}}
    QPushButton#nav:checked,QPushButton:checked {{background:{soft};color:{accent};font-weight:500}}
    QPushButton#primary {{background:#1559c5;color:white;padding:6px 15px;border-radius:16px}}
    QPushButton#tab,QPushButton#active {{border-radius:0;border:0;border-bottom:2px solid {line};padding:6px 12px}}

    QPushButton#copy {{color:{accent}}}
    QPushButton#choice,QPushButton#option,QPushButton#preset {{
        background:{choice};color:{ink};border:1px solid {outline};padding:6px 7px;min-height:23px
    }}
    QPushButton#preset {{padding:4px 2px;font:14px "{body}"}}
    QPushButton#choice:hover,QPushButton#preset:hover {{background:{soft};border-color:{accent};color:{accent}}}
    QPushButton#choice:checked {{background:{checked};border-color:{checked};color:{"#112741" if dark else "white"};font-weight:500}}
    QPushButton#choice:focus,QPushButton#preset:focus {{border:1px solid {accent}}}
    QPushButton#tab {{background:{bg};border-bottom:2px solid {line};color:{sub}}}
    QPushButton#active {{background:{soft};border-bottom:2px solid {accent};color:{accent}}}
    QPushButton#tab:hover {{background:{soft};color:{accent}}}
    QPushButton#primary:disabled {{background:{choice};color:{sub}}}
    QPushButton#option:hover,QPushButton#option:focus {{background:{soft};color:{accent};border-color:{accent}}}
    QPushButton:hover,QPushButton#nav:hover,QMenu::item:selected,QListWidget::item:selected {{background:{soft};color:{accent}}}
    QPushButton#primary:hover {{background:#124697;color:white}}
    QPushButton:disabled,QPushButton#copy:disabled {{color:#929aa5}}
    QScrollBar:vertical {{background:transparent;width:6px}}
    QScrollBar::handle:vertical {{background:{line};min-height:22px;border-radius:3px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0}}
    QComboBox QAbstractItemView {{background:{paper};selection-background-color:#1559c5;selection-color:white}}
    QListWidget::item {{padding:10px;border-bottom:1px solid {line}}}
    QMenu {{border:1px solid {line}}}
    QMenu::item {{padding:7px 18px}}
    QToolTip {{background:{paper};color:{ink}}}
    """
