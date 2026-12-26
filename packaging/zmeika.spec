# Сборка игры: pyinstaller packaging/zmeika.spec
import os
import sys

root = os.path.dirname(SPECPATH)
datas = [(os.path.join(root, 'assets'), 'assets')]
hooks = []
if sys.platform.startswith('linux'):
    hooks = ['certificates_linux.py']
elif sys.platform == 'win32':
    # На чистой Windows корневого сертификата сервера может ещё не быть
    import certifi
    datas.append((certifi.where(), '.'))
    hooks = ['certificates_windows.py']
work = Analysis(
    [os.path.join(root, 'Snake.py')],
    pathex=[root],
    datas=datas,
    runtime_hooks=[os.path.join(SPECPATH, hook) for hook in hooks],
    excludes=['tkinter', 'numpy', 'unittest', 'pydoc'],
)
program = EXE(
    PYZ(work.pure), work.scripts, exclude_binaries=True,
    name='zmeika', console=False, icon=os.path.join(SPECPATH, 'icon.ico'),
)
COLLECT(program, work.binaries, work.datas, name='zmeika')
