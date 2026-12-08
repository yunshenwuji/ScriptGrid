"""显式运行的格式回归与浏览器样本工具；不加载 OCR，不修改黄金样本。"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent


def digest(path, algorithm='sha256'):
    result = hashlib.new(algorithm)
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def report_path(args):
    return args.output / f'{args.mode}.json'


def save_report(args, data):
    args.output.mkdir(parents=True, exist_ok=True)
    report_path(args).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(data, ensure_ascii=False), flush=True)


def make_browser_fixtures(args):
    from pgsreader import PGSReader
    frames = PGSReader(str(args.input)).displaysets[:8]
    valid = bytearray()
    partial = bytearray()
    corrupted = False
    seen_images = 0
    for frame in frames:
        for segment in frame.segments:
            data = bytearray(segment.bytes)
            valid.extend(data)
            if segment.type == 'ODS':
                seen_images += 1
                if seen_images == 2:
                    # 保持段和时间轴完整，只把一个图像的宽度改为 1，触发真实解码越界。
                    data[20:22] = (1).to_bytes(2, 'big')
                    corrupted = True
            partial.extend(data)
    if not corrupted:
        raise RuntimeError('源文件前八帧没有足够图像生成部分失败样本')
    (args.output / 'short-valid.sup').write_bytes(valid)
    (args.output / 'short-partial.sup').write_bytes(partial)
    return {'passed': True, 'frames': len(frames), 'fixtures': ['short-valid.sup', 'short-partial.sup'],
            'source_sha256': digest(args.input), 'corrupted_images': 1}


def verify_formats(args):
    import subtitle_converter
    from compare import compare_files
    cases = [
        ('ass/input.ass', 'ass_to_srt', 'ass/output.srt'),
        ('ass/input.ass', 'subtitle_to_excel', 'ass/output.xlsx'),
        ('ass/input.ass', 'auto_narration_timing', 'ass/narration_output.srt'),
        ('srt/input.srt', 'subtitle_to_excel', 'srt/output.xlsx'),
        ('srt/input.srt', 'auto_narration_timing', 'srt/narration_output.srt'),
        ('xlsx/input.xlsx', 'xlsx_to_srt', 'xlsx/output.srt'),
        ('sup/input.sup', 'auto_narration_timing', 'sup/narration_input.srt'),
    ]
    results = []
    for number, (source, kind, expected) in enumerate(cases):
        reference = ROOT / 'test' / expected
        original_hash = digest(reference)
        destination = args.output / f'format-{number}{reference.suffix}'
        subtitle_converter.convert_with_progress(str(ROOT / 'test' / source), str(destination), kind)
        result = compare_files(str(destination), str(reference))
        result.update(source=source, conversion=kind, golden_unchanged=digest(reference) == original_hash)
        results.append(result)
    return {'passed': all(item['match'] and item['golden_unchanged'] for item in results), 'cases': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('formats', 'fixtures'))
    parser.add_argument('--input', type=Path, default=ROOT / 'test' / 'sup' / 'input.sup')
    parser.add_argument('--output', type=Path, default=ROOT / 'test' / '.verification')
    args = parser.parse_args()
    args.input, args.output = args.input.resolve(), args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT))
    try:
        if args.mode == 'formats':
            data = verify_formats(args)
        else:
            data = make_browser_fixtures(args)
        save_report(args, data)
        return 0 if data['passed'] else 1
    except Exception as exc:
        save_report(args, {'passed': False, 'error': str(exc), 'traceback': traceback.format_exc()})
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
