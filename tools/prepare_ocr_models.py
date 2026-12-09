"""显式准备 PP-OCRv6 官方 ONNX 模型；固定 revision 和 SHA-256，应用运行时不下载。"""

import argparse
import importlib.metadata
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import constants
from ocr.model_assets import digest, manifest, model_root, resolve_models


def prepare(tier, destination, source=None):
    specification = manifest()
    destination.mkdir(parents=True, exist_ok=True)
    package = importlib.metadata.distribution('paddleocr')
    license_source = next(package.locate_file(file) for file in package.files if str(file).endswith('.dist-info/LICENSE'))
    license_target = destination / 'LICENSE.txt'
    if not license_target.exists():
        shutil.copyfile(license_source, license_target)
    for kind in ('det', 'rec'):
        name = f'PP-OCRv6_{tier}_{kind}'
        model = specification['models'][name]
        target = destination / name
        if target.exists():
            if any(not (target / file).is_file() or digest(target / file) != expected
                   for file, expected in model['files'].items()):
                raise RuntimeError(f'已有模型不完整或校验失败，拒绝覆盖：{target}')
            print(f'模型已通过校验：{name}')
            continue
        with tempfile.TemporaryDirectory(prefix='.model-', dir=destination) as staging:
            stage = Path(staging) / name
            stage.mkdir()
            for filename, expected in model['files'].items():
                file = stage / filename
                if source is not None:
                    shutil.copyfile(source / name / filename, file)
                else:
                    url = f'https://huggingface.co/{model["repository"]}/resolve/{model["revision"]}/{filename}'
                    print(f'下载模型资产：{name}/{filename}', flush=True)
                    with urlopen(Request(url, headers={'User-Agent': 'ScriptGrid-model-preparer'}), timeout=120) as response:
                        with file.open('wb') as stream:
                            shutil.copyfileobj(response, stream)
                if digest(file) != expected:
                    raise RuntimeError(f'SHA-256 校验失败：{name}/{filename}')
            # 原始 Apache-2.0 模型权利归属及来源随资产一起交付。
            (stage / 'NOTICE.txt').write_text(
                f'{specification["copyright"]}\nLicense: {specification["license"]}\n'
                f'{specification["license_url"]}\nSource: https://huggingface.co/{model["repository"]}\n'
                f'Revision: {model["revision"]}\n', encoding='utf-8')
            shutil.copyfile(ROOT / 'ocr' / 'model_manifest.json', stage / 'manifest.json')
            stage.rename(target)
        print(f'模型准备完成：{name}')
    resolve_models(tier, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tier', choices=('small', 'medium', 'all'),
                        default=constants.OCR_DESKTOP_MODEL_TIER, help='模型档位，默认 medium')
    parser.add_argument('--source-dir', type=Path, help='可选的离线模型来源目录；仍验证固定官方 SHA-256')
    parser.add_argument('--destination', type=Path, default=model_root())
    parser.add_argument('--verify-only', action='store_true', help='仅校验，不下载、不复制、不覆盖')
    args = parser.parse_args()
    tiers = ('small', 'medium') if args.tier == 'all' else (args.tier,)
    for tier in tiers:
        if args.verify_only:
            resolve_models(tier, args.destination)
            print(f'{tier} 模型离线校验通过')
        else:
            prepare(tier, args.destination, args.source_dir)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
