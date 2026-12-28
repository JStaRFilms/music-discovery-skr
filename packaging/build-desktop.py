"""Build an unsigned, local Windows x64 installer. Run from the repository root."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'desktop-build'
STAGE = ROOT / 'data' / 'pkg'  # Leave room for deeply nested wheel licenses on Windows.
PROGRAMS = Path(os.environ['ProgramFiles(x86)'])


def verified(path, expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'Unexpected SHA-256: {path}')
    return path


def asset(name, url, expected):
    path = DATA / name
    if not path.exists():
        tmp = path.with_suffix('.partial')
        urlretrieve(url, tmp)
        verified(tmp, expected).replace(path)
    return verified(path, expected)


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def build():
    os.chdir(ROOT)
    if STAGE.exists():
        raise SystemExit(f'Use a clean staging directory. Inspect and move aside {STAGE} before rebuilding.')
    STAGE.mkdir(parents=True)
    run('npm.cmd', 'ci', '--no-fund', '--no-audit', cwd='web')
    run('npm.cmd', 'run', 'build', cwd='web')
    shutil.copytree('web/dist', STAGE / 'web/dist')
    shutil.copytree('src/music_discovery', STAGE / 'src/music_discovery', ignore=shutil.ignore_patterns('__pycache__'))

    python = asset('python.zip', 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip',
                   '009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b')
    runtime = STAGE / 'runtime'
    with ZipFile(python) as archive:
        archive.extractall(runtime)
    (runtime / 'python311._pth').write_text('python311.zip\n.\np\n../src\n')
    env = DATA / 'deps'
    run('uv', 'sync', '--frozen', '--no-install-project', '--no-dev', '--extra', 'app', '--extra', 'embed',
        env={**os.environ, 'UV_PROJECT_ENVIRONMENT': str(env)})
    # Keep wheel metadata, package data and licenses. No venv launcher or developer paths.
    shutil.copytree(env / 'Lib/site-packages', runtime / 'p', ignore=shutil.ignore_patterns('__pycache__', '_virtualenv.*'))
    crt = PROGRAMS / 'Microsoft Visual Studio/2022/BuildTools/VC/Redist/MSVC'
    for dll in sorted(crt.glob('*/x64/Microsoft.VC143.CRT'))[-1].glob('*.dll'):
        shutil.copyfile(dll, runtime / dll.name)

    with ZipFile(asset('webview.zip', 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.3537.50/microsoft.web.webview2.1.0.3537.50.nupkg',
                       '5ea526bbd728adda0da4d31219267e96460494a427e4894c4e09d9f320f4b9aa')) as archive:
        for member in ['lib/net462/Microsoft.Web.WebView2.Core.dll', 'lib/net462/Microsoft.Web.WebView2.WinForms.dll',
                       'runtimes/win-x64/native/WebView2Loader.dll']:
            (STAGE / Path(member).name).write_bytes(archive.read(member))
        (STAGE / 'WebView2-LICENSE.txt').write_bytes(archive.read('LICENSE.txt'))
    for package in ['react', 'react-dom', 'scheduler']:
        shutil.copyfile(ROOT / 'web/node_modules' / package / 'LICENSE', STAGE / f'{package}-LICENSE.txt')
    tools = STAGE / 'tools'
    tools.mkdir()
    for name, digest in [('ffmpeg.exe', '81b5832f6c548d64feba0ec7d643397e2351d9f3460a65c6c296956045eebaea'),
                         ('ffprobe.exe', '421dbc81a3d758dfe114534ff48ef47a61ef91896eb4b9e819609a8752ab8272')]:
        shutil.copyfile(verified(Path(shutil.which(name)), digest), tools / name)
    shutil.copyfile(asset('COPYING.GPLv3', 'https://raw.githubusercontent.com/FFmpeg/FFmpeg/n8.0/COPYING.GPLv3',
                          '8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903'), tools / 'COPYING.GPLv3')
    shutil.copyfile('packaging/ThirdParty.txt', STAGE / 'ThirdParty.txt')
    run(Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe', '/nologo', '/target:winexe',
        '/platform:x64', '/out:MusicDiscovery.exe', '/r:Microsoft.Web.WebView2.Core.dll',
        '/r:Microsoft.Web.WebView2.WinForms.dll', ROOT / 'packaging/Desktop.cs', cwd=STAGE)
    run(PROGRAMS / 'Inno Setup 6/ISCC.exe', '/Qp', 'packaging/Desktop.iss')


if __name__ == '__main__':
    build()
