"""校验 pyproject.toml 声明与 uv.lock 一致，并保证每个平台只安装一个 ONNX Runtime 发行包。"""

import argparse
from pathlib import Path
import subprocess
import tomllib

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
# 受支持的部署平台；uv.lock 为跨平台锁，无需再按平台分别编译。
TARGETS = {'windows': 'x86_64-pc-windows-msvc', 'linux': 'x86_64-manylinux_2_28'}
PYTHON_VERSION = (ROOT / '.python-version').read_text(encoding='utf-8').strip()
RUNTIMES = {'onnxruntime', 'onnxruntime-directml', 'onnxruntime-gpu', 'onnxruntime-openvino'}


def target_environment(platform):
    """校验跨平台锁时使用目标平台标记，不能套用宿主机的 sys_platform。"""
    windows = platform == 'windows'
    environment = default_environment()
    environment.update(
        sys_platform='win32' if windows else 'linux',
        os_name='nt' if windows else 'posix',
        platform_system='Windows' if windows else 'Linux',
        platform_machine='AMD64' if windows else 'x86_64',
        python_version='3.13', python_full_version=PYTHON_VERSION,
        implementation_name='cpython', implementation_version=PYTHON_VERSION,
        platform_python_implementation='CPython', extra='',
    )
    return environment


def _requirements(text, platform):
    """按目标平台解析 requirements 文本，产出固定到单一版本的 (包名, 版本)。"""
    for line in text.splitlines():
        line = line.strip().removesuffix('\\').strip()
        if not line or line.startswith(('#', '--')):
            continue
        requirement = Requirement(line)
        if requirement.marker and not requirement.marker.evaluate(target_environment(platform)):
            continue
        specifiers = list(requirement.specifier)
        if len(specifiers) != 1 or specifiers[0].operator != '==':
            raise RuntimeError(f'依赖必须固定到单一版本：{line}')
        yield canonicalize_name(requirement.name), specifiers[0].version


def pins(text, platform):
    return dict(_requirements(text, platform))


def conflicts(text, platform):
    """同一平台下同名包出现多个版本时返回包名，避免字典覆盖掩盖跨平台锁内的冲突。"""
    versions = {}
    names = []
    for name, version in _requirements(text, platform):
        if versions.setdefault(name, version) != version and name not in names:
            names.append(name)
    return names


def declarations():
    """读取 pyproject.toml 的直接依赖声明，拼成 requirements 文本。"""
    with (ROOT / 'pyproject.toml').open('rb') as file:
        dependencies = tomllib.load(file)['project']['dependencies']
    return '\n'.join(dependencies)


def locked():
    """导出 uv.lock 中的全部依赖（含平台标记），用于按平台核对。"""
    result = subprocess.run(
        ['uv', 'export', '--frozen', '--no-emit-project', '--no-hashes', '--format', 'requirements-txt', '--quiet'],
        cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8',
    )
    return result.stdout


def verify(declarations_text, locked_text):
    for platform in TARGETS:
        requirements = pins(declarations_text, platform)
        locked_pins = pins(locked_text, platform)
        mismatch = [name for name, version in requirements.items() if locked_pins.get(name) != version]
        if mismatch:
            raise RuntimeError(f'uv.lock 与 pyproject.toml 声明不一致：{", ".join(mismatch)}；请执行 uv lock 重新生成锁')
        conflicting = conflicts(locked_text, platform)
        if conflicting:
            raise RuntimeError(f'uv.lock 在 {platform} 平台存在同名多版本冲突：{", ".join(conflicting)}')
        expected_runtime = 'onnxruntime-directml' if platform == 'windows' else 'onnxruntime'
        if RUNTIMES.intersection(locked_pins) != {expected_runtime}:
            raise RuntimeError(f'uv.lock 在 {platform} 平台必须且只能包含 {expected_runtime}')
        print(f'{platform} 平台直接依赖与运行时互斥检查通过')


def check():
    result = subprocess.run(['uv', 'lock', '--check'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if result.returncode != 0:
        raise RuntimeError('uv.lock 与 pyproject.toml 不一致，请执行 uv lock 重新生成锁')
    verify(declarations(), locked())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='仅检查，不更新锁文件')
    args = parser.parse_args()
    if not args.check:
        subprocess.run(['uv', 'lock'], cwd=ROOT, check=True)
    check()


if __name__ == '__main__':
    main()
