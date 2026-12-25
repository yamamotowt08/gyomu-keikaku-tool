#!/usr/bin/env python3
"""Windows 用のアプリ（EXE 1 つ）と HTML 版を作る。

    PATH=$HOME/.dotnet:$PATH python3 build_app.py

1. build.py で、部品を中に入れた HTML 版（dist/業務計画書づくり.html）を作り、app/tool.html にコピーする
2. app/ の起動アプリ（.NET Framework 4.8 + WebView2）をビルドする。ツール本体と WebView2 の DLL は EXE の中に入る
3. dist/ に 業務計画書づくり.exe と、EXE と HTML 版を入れた GyomuKeikaku.zip、リリース用の gyomu-keikaku-tool.html を作る
   （ZIP の中の日本語のファイル名は、日本語の Windows で文字化けしないように Shift_JIS で書く）
4. 公開ページ（GitHub Pages）用に、部品入りの HTML 版を index.html としてコピーする（会社のネットで部品が読めなくても動くように）
5. 公開ページの download/ に、配る ZIP と HTML 版の ZIP を置く（会社のパソコンではリリースのファイルを落とせないので）
"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = HERE / 'dist' / '業務計画書づくり.html'
TOOL = HERE / 'app' / 'tool.html'
EXE = HERE / 'app' / 'bin' / 'Release' / 'net48' / 'GyomuKeikaku.exe'
APP_NAME = '業務計画書づくり.exe'
ZIP_NAME = 'GyomuKeikaku.zip'
RELEASE_HTML = 'gyomu-keikaku-tool.html'
HTML_ZIP = 'gyomu-keikaku-html.zip'     # 公開ページの download/ に置く HTML 版


class ShiftJisName(zipfile.ZipInfo):
    def _encodeFilenameFlags(self):
        return self.filename.encode('cp932'), self.flag_bits & ~0x800


# 1. HTML 版
subprocess.run([sys.executable, str(HERE / 'build.py')], check=True)
html = HTML.read_text(encoding='utf-8')
if '<script src=' in html:
    raise SystemExit('まだ外部の部品を読み込む場所が残っています')
shutil.copy2(HTML, TOOL)
print(f'app/tool.html を作りました（{TOOL.stat().st_size // 1024} KB）')

# 2. アプリ
print('> dotnet build -c Release')
subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=HERE / 'app', check=True)

# 3. 配るもの（EXE が止められたときのために、ブラウザ版の HTML も ZIP に入れる）
shutil.copy2(EXE, HERE / 'dist' / APP_NAME)
with zipfile.ZipFile(HERE / 'dist' / ZIP_NAME, 'w') as z:
    for src, name in ((EXE, APP_NAME), (HTML, HTML.name)):
        info = ShiftJisName.from_file(src, name)
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, src.read_bytes())
shutil.copy2(HTML, HERE / 'dist' / RELEASE_HTML)

# 4. 公開ページ
shutil.copy2(HTML, HERE / 'index.html')
print('index.html（公開ページ）を作りました')

# 5. 会社のパソコンでは GitHub のリリースからダウンロードできない（クリックできない）ので、
#    公開ページ（github.io）の中にも置いて、画面のリンク（公開ページのときだけ出る）から落とせるようにする
DL = HERE / 'download'
DL.mkdir(exist_ok=True)
shutil.copy2(HERE / 'dist' / ZIP_NAME, DL / ZIP_NAME)
with zipfile.ZipFile(DL / HTML_ZIP, 'w') as z:
    info = ShiftJisName.from_file(HTML, HTML.name)
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, HTML.read_bytes())
print(f'download/ に {ZIP_NAME}・{HTML_ZIP} を置きました（公開ページの「ダウンロード」から落とせる）')
for f in sorted((HERE / 'dist').iterdir()):
    print(f'dist/{f.name}（{f.stat().st_size // 1024} KB）')
