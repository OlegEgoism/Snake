# Сборка игры: pyinstaller packaging/zmeika.spec
import os
import sys

root = os.path.dirname(SPECPATH)
linux = sys.platform.startswith('linux')
work = Analysis(
    [os.path.join(root, 'Snake.py')],
    pathex=[root],
    datas=[(os.path.join(root, 'assets'), 'assets')],
    runtime_hooks=[os.path.join(SPECPATH, 'certificates.py')] if linux else [],
    excludes=['tkinter', 'numpy', 'unittest', 'pydoc'],
)
program = EXE(
    PYZ(work.pure), work.scripts, exclude_binaries=True,
    name='zmeika', console=False, icon=os.path.join(SPECPATH, 'icon.ico'),
)
COLLECT(program, work.binaries, work.datas, name='zmeika')
