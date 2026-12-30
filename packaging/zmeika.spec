# Сборка игры: pyinstaller packaging/zmeika.spec
import os
import sys

root = os.path.dirname(SPECPATH)
mac = sys.platform == 'darwin'
datas = [(os.path.join(root, 'assets'), 'assets')]
hooks = []
if sys.platform.startswith('linux'):
    hooks = ['certificates_linux.py']
else:
    import certifi
    datas.append((certifi.where(), '.'))
    hooks = ['certificates_bundled.py']
work = Analysis(
    [os.path.join(root, 'Snake.py')],
    pathex=[root],
    datas=datas,
    runtime_hooks=[os.path.join(SPECPATH, hook) for hook in hooks],
    excludes=['tkinter', 'numpy', 'unittest', 'pydoc'],
)
if sys.platform.startswith('linux'):
    # Эти библиотеки есть в любой системе. Если везти свои, старые, драйвер
    # видеокарты на новом Linux не загрузится, и рисовать будет процессор
    SYSTEM = 'libstdc++.so.6', 'libgcc_s.so.1'
    work.binaries = [item for item in work.binaries if os.path.basename(item[0]) not in SYSTEM]
program = EXE(
    PYZ(work.pure), work.scripts, exclude_binaries=True,
    name='zmeika', console=False,
    icon=os.path.join(SPECPATH, 'icon.icns' if mac else 'icon.ico'),
    target_arch='universal2' if mac else None,  # и для Apple, и для Intel
)
files = COLLECT(program, work.binaries, work.datas, name='zmeika')
if mac:
    version = os.environ.get('VERSION', '0').split('-')[0]
    BUNDLE(
        files, name='Zmeika.app', icon=os.path.join(SPECPATH, 'icon.icns'),
        bundle_identifier='io.github.olegegoism.zmeika', version=version,
        info_plist={
            'CFBundleDisplayName': 'Змейка',
            'CFBundleShortVersionString': version,
            'CFBundleDevelopmentRegion': 'en',
            'LSApplicationCategoryType': 'public.app-category.arcade-games',
            'NSHighResolutionCapable': True,
            'NSLocalNetworkUsageDescription':
                'Play with a friend on your home network. Игра вдвоём в домашней сети.',
        },
    )
