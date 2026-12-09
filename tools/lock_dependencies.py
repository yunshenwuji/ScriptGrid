"""以 requirements.txt 为唯一手工声明源，生成或检查 Python 3.13 的平台部署锁。"""

import argparse
from pathlib import Path
import subprocess

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
TARGETS = {'windows': 'x86_64-pc-windows-msvc', 'linux': 'x86_64-manylinux_2_28'}
PYTHON_VERSION = (ROOT / '.python-version').read_text(encoding='utf-8').strip()
RUNTIMES = {'onnxruntime', 'onnxruntime-directml', 'onnxruntime-gpu', 'onnxruntime-openvino'}


def target_environment(platform):
    """校验交叉平台锁时使用目标平台标记，不能套用宿主机的 sys_platform。"""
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


def pins(text, platform):
    result = {}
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
        result[canonicalize_name(requirement.name)] = specifiers[0].version
    return result


def check():
    declarations = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    for platform in TARGETS:
        requirements = pins(declarations, platform)
        path = ROOT / f'requirements-{platform}-py313.lock'
        locked = pins(path.read_text(encoding='utf-8'), platform)
        mismatch = [name for name, version in requirements.items() if locked.get(name) != version]
        if mismatch:
            raise RuntimeError(f'{path.name} 与声明不一致：{", ".join(mismatch)}；请重新生成部署锁')
        expected_runtime = 'onnxruntime-directml' if platform == 'windows' else 'onnxruntime'
        if RUNTIMES.intersection(locked) != {expected_runtime}:
            raise RuntimeError(f'{path.name} 必须且只能包含 {expected_runtime}')
        print(f'{platform} 部署锁直接依赖与运行时互斥检查通过')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='仅检查，不修改锁文件')
    args = parser.parse_args()
    if not args.check:
        for platform, target in TARGETS.items():
            subprocess.run([
                'uv', 'pip', 'compile', 'requirements.txt', '--python-version', PYTHON_VERSION,
                '--python-platform', target, '--no-python-downloads', '--generate-hashes', '--only-binary', ':all:',
                '--no-header', '--quiet', '--index-url', 'https://pypi.org/simple',
                '--output-file', f'requirements-{platform}-py313.lock',
            ], cwd=ROOT, check=True)
    check()


if __name__ == '__main__':
    main()
