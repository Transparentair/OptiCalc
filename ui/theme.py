def theme(dark: bool) -> str:
    """为 Qt 控件生成浅色或深色主题。"""
    bg, panel, ink, sub, edge, accent, soft = (
        ("#141e2b", "#1e2b3a", "#e6eff9", "#a3b6ca", "#354659", "#80bffd", "#233e59")
        if dark
        else (
            "#f2f5f9",
            "#ffffff",
            "#182d45",
            "#586e86",
            "#dae3ed",
            "#195ea6",
            "#e5f0fd",
        )
    )
    return f"""
    QWidget {{font: 10pt "Microsoft YaHei UI"; color:{ink};}}
    QMainWindow,QDialog,QWidget#base,QScrollArea {{background:{bg}; border:0;}}
    QFrame#panel,QWidget#panel,QMenu,QListWidget {{background:{panel};border:1px solid {edge};border-radius:8px}}
    QLabel {{background:transparent;border:none;}}
    QLabel#title {{font-size:16pt;font-weight:700;}}
    QLabel#brand {{font: bold 19pt "Segoe UI";color:{accent};}}
    QLabel#sub {{color:{sub};font-size:9pt;}}
    QLabel#head {{font-weight:bold;color:{accent};}}
    QLabel#error {{color:#dc5748;font-size:9pt;}}
    QPushButton,QComboBox,QSpinBox,QLineEdit,QKeySequenceEdit {{background:{panel}; border:1px solid {edge};border-radius:5px;padding:5px 8px;min-height:20px;}}
    QLineEdit {{font:11pt "Consolas";selection-background-color:#3077ba;}}
    QLineEdit[known="false"] {{color:{accent}; background:{soft};border-color:{soft};}}
    QLineEdit:focus,QPushButton:hover,QComboBox:hover {{border-color:{accent};}}
    QLineEdit[bad="true"] {{border-color:#dc5748;}}
    QPushButton#nav {{text-align:left;border:none;padding:7px 12px;}}
    QPushButton#nav:checked,QPushButton:hover,QMenu::item:selected,QListWidget::item:selected {{color:{accent};background:{soft};}}
    QPushButton#primary {{background:#2268ac;color:white;border-color:#2268ac;}}
    QPushButton#primary:hover {{background:#185797;}}
    QScrollBar:vertical {{background:transparent;width:9px;}}
    QScrollBar::handle:vertical {{background:{edge};min-height:25px;border-radius:4px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QComboBox QAbstractItemView {{background:{panel};selection-background-color:#397bc0;}}
    QListWidget::item {{padding:10px;border-bottom:1px solid {edge};}}
    QMenu::item {{padding:7px 18px;}}
    QToolTip {{background:{panel};color:{ink};}}
    """
