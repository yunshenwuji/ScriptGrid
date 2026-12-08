"""使用 uv 安装可选 Intel 插件；Windows DirectML 已由基础平台锁管理。"""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def requirement_lines():
    return (PROJECT_ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()


def backend_requirement(backend):
    pattern = re.compile(r'^# ocr-backend: (openvino) ([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)$')
    for line in requirement_lines():
        match = pattern.fullmatch(line.strip())
        if match and match[1] == backend:
            return match[2], match[3]
    raise RuntimeError(f'requirements.txt 缺少 {backend} 版本声明')


def plugin_lock(backend, package, version):
    """哈希锁必须与 requirements.txt 声明一致，避免只按版本号信任镜像源提供的文件。"""
    path = PROJECT_ROOT / f'requirements-ocr-backend-{backend}-linux.lock'
    text = path.read_text(encoding='utf-8')
    declaration = re.search(rf'^{re.escape(package)}==([A-Za-z0-9_.+-]+)\s*\\?$', text, re.MULTILINE)
    if declaration is None or declaration[1] != version:
        raise RuntimeError(f'{path.name} 与 requirements.txt 的 {backend} 版本声明不一致')
    if not re.search(r'^\s+--hash=sha256:[0-9a-f]{64}\s*$', text, re.MULTILINE):
        raise RuntimeError(f'{path.name} 缺少 SHA-256 哈希声明')
    return path


def install_plugin(index_arguments):
    """插件与标准 ORT 共存；无需独立目录，也不向 Windows 环境覆盖安装 ORT。"""
    if sys.platform != 'linux' or platform.machine().lower() not in {'x86_64', 'amd64'}:
        raise RuntimeError('当前 OpenVINO 安装入口仅面向 Linux x64；Windows 集显请使用 DirectML')
    package, version = backend_requirement('openvino')
    lock = plugin_lock('openvino', package, version)
    command = ['uv', 'pip', 'install', '--python', sys.executable, '--only-binary', ':all:', '--no-cache',
               '--require-hashes', '-r', str(lock)]
    if sys.prefix == sys.base_prefix:
        command.append('--system')
    subprocess.run([*command, *index_arguments], check=True)
    print('OpenVINO 插件已安装到当前 Python 环境；完成核显设备映射后设置 SCRIPTGRID_OCR_BACKEND=openvino 并重启。')


def install_intel_driver():
    """供可选 Docker 构建调用；只安装固定官方包，不添加发行版软件源。"""
    if sys.platform != 'linux' or platform.machine().lower() not in {'x86_64', 'amd64'} or os.geteuid() != 0:
        raise RuntimeError('Intel 驱动安装仅支持 Linux x64 root 环境；请在可选 Docker 构建中使用')
    pattern = re.compile(r'^# ocr-driver: (https://\S+) ([0-9a-f]{64})$')
    assets = []
    for line in requirement_lines():
        match = pattern.fullmatch(line.strip())
        if match:
            url, checksum = match.groups()
            parsed = urlparse(url)
            if parsed.netloc != 'github.com' or not parsed.path.startswith('/intel/'):
                raise RuntimeError('驱动包必须来自 Intel 官方 GitHub 发布地址')
            filename = unquote(Path(parsed.path).name)
            if not filename.endswith('_amd64.deb'):
                raise RuntimeError('驱动资产不是预期的 x64 Debian 包')
            assets.append((url, checksum, filename))
    if not assets:
        raise RuntimeError('缺少 Intel 驱动包及校验值声明')
    with tempfile.TemporaryDirectory(prefix='scriptgrid-intel-driver-') as work:
        packages = []
        for url, expected, filename in assets:
            destination = Path(work) / filename
            digest = hashlib.sha256()
            print(f'下载并校验 Intel 驱动：{filename}')
            with urlopen(Request(url, headers={'User-Agent': 'ScriptGrid-backend-installer'}), timeout=60) as response:
                with destination.open('wb') as output:
                    while chunk := response.read(1024 * 1024):
                        digest.update(chunk)
                        output.write(chunk)
            if digest.hexdigest() != expected:
                raise RuntimeError(f'驱动包 SHA256 校验失败：{filename}')
            packages.append(str(destination))
        subprocess.run(['apt-get', 'update'], check=True)
        subprocess.run([
            'apt-get', 'install', '-y', '--no-install-recommends', '--no-remove',
            'ocl-icd-libopencl1', *packages,
        ], check=True)


def main():
    parser = argparse.ArgumentParser(description='通过 uv 安装 Linux Intel 插件；请先停止应用并安装基础平台锁')
    parser.add_argument('backend', choices=('openvino',))
    parser.add_argument('--index-url', help='可选 Python 包镜像源地址')
    parser.add_argument('--intel-driver', action='store_true', help='仅供 Linux x64 可选 Docker 构建安装 Intel 用户态驱动')
    arguments = parser.parse_args()
    index_arguments = ['--index-url', arguments.index_url] if arguments.index_url else []
    try:
        if arguments.intel_driver:
            install_intel_driver()
        install_plugin(index_arguments)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'可选后端安装失败：{exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
