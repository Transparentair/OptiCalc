# -*- mode: python ; coding: utf-8 -*-
a=Analysis(['main.py'],pathex=[],binaries=[],datas=[('VERSION','.'),('optical.ico','.'),('ui/chevron.svg','ui')],hiddenimports=[],
    excludes=['matplotlib','IPython','pandas','tkinter','pytest','PySide6.QtWebEngineCore','PySide6.QtQml','PySide6.QtQuick','PySide6.QtOpenGLWidgets','OpenGL','scipy.linalg','scipy.optimize','scipy.stats','scipy.special','scipy.sparse'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='OptiCalc',console=False,upx=False,icon='optical.ico')
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='OptiCalc')
