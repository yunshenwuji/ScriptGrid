"""SUP 时间轴解析、任务内帧去重与 OCR 编排。"""

import hashlib
import logging
import time

import constants
from exceptions import ConversionCancelled, SupParseError
from pgsreader import PGSReader
from imagemaker import make_image
from ocr.engine import SupOcrEngine
from ocr.language_detector import validate_language_codes
from ocr.runtime import check_cancelled, get_settings, increment, measure

logger = logging.getLogger(__name__)


def _convert_pgs_timestamp_to_srt(pts_time):
    """PGSReader 输出毫秒；保持既有负值钳位和异常回退。"""
    try:
        if pts_time < 0:
            logger.warning('负数时间戳：%s', pts_time)
            pts_time = 0
        total_ms = int(pts_time)
        hours = total_ms // 3600000
        minutes = (total_ms % 3600000) // 60000
        seconds = (total_ms % 60000) // 1000
        milliseconds = total_ms % 1000
        return f'{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}'
    except Exception as exc:
        logger.warning('时间戳转换失败 (%s)：%s', pts_time, exc)
        return '00:00:00,000'


def _frame_ocr_key(ods, pds):
    """保留既有 RLE、尺寸、调色板 Y/Alpha 指纹，不扩大去重范围。"""
    digest = hashlib.blake2b(digest_size=16)
    digest.update(ods.img_data)
    digest.update(ods.width.to_bytes(2, 'big'))
    digest.update(ods.height.to_bytes(2, 'big'))
    for entry in pds.palette:
        digest.update(bytes((entry.Y, entry.Alpha)))
    return digest.digest()


def _segments(displayset):
    first = {}
    for segment in displayset.segments:
        first.setdefault(segment.type, segment)
    return first.get('PCS'), first.get('PDS'), first.get('ODS')


class _Progress:
    def __init__(self, callback):
        self.callback = callback
        self.last_time = 0.0
        self.last_phase = None

    def send(self, current, total, count, phase, force=False):
        check_cancelled()
        now = time.monotonic()
        phase_changed = phase != self.last_phase
        if phase_changed:
            logger.info('SUP 阶段切换：%s -> %s', self.last_phase or 'starting', phase)
        if not self.callback:
            self.last_time, self.last_phase = now, phase
            return
        if not force and not phase_changed and now - self.last_time < get_settings().progress_interval:
            return
        self.callback(
            current, total, f'正在处理第 {current}/{total} 帧...',
            current_frame=current, total_frames=total, subtitle_count=count,
            phase=phase, percentage=min(99, int(current * 100 / total)) if total else 0,
        )
        self.last_time, self.last_phase = now, phase


def _read_displaysets(file_path, progress):
    progress.send(0, 0, 0, 'file_parsing', force=True)
    with measure('pgs_parsing'):
        reader = PGSReader(file_path, cancel_check=check_cancelled)
        displaysets = reader.displaysets
    if not displaysets:
        raise SupParseError('无法从 SUP 文件中提取字幕数据')
    logger.info('找到 %s 个 SUP 字幕帧', len(displaysets))
    return displaysets


def _end_pts(displaysets, index, start_pts, clamp_future=False):
    if index + 1 < len(displaysets):
        next_pcs, _, _ = _segments(displaysets[index + 1])
        if next_pcs:
            return next_pcs.pts
        end_pts = start_pts + 2000
        if clamp_future:
            for future_index in range(index + 1, len(displaysets)):
                check_cancelled()
                future_pcs, _, _ = _segments(displaysets[future_index])
                if future_pcs:
                    return min(end_pts, future_pcs.pts)
        return end_pts
    return start_pts + 2000


def _decode_image(ods, pds):
    check_cancelled()
    increment('image_decodes')
    with measure('image_decoding'):
        return make_image(ods, pds)


def parse_sup_timeline_only(file_path, progress_callback=None):
    """自动打轴只解析时间轴，不创建 Reader 或推理 Session。"""
    progress = _Progress(progress_callback)
    try:
        displaysets = _read_displaysets(file_path, progress)
        data = []
        for index, displayset in enumerate(displaysets):
            check_cancelled()
            try:
                pcs, pds, ods = _segments(displayset)
                if pcs and pds and ods:
                    end_pts = _end_pts(displaysets, index, pcs.pts, clamp_future=True)
                    data.append([
                        str(len(data) + 1), _convert_pgs_timestamp_to_srt(pcs.pts),
                        _convert_pgs_timestamp_to_srt(end_pts), '',
                    ])
            except ConversionCancelled:
                raise
            except Exception as exc:
                increment('failed_frames')
                logger.warning('解析时间轴帧 %s 失败：%s', index, exc)
            progress.send(index + 1, len(displaysets), len(data), 'timeline_parsing')
        progress.send(len(displaysets), len(displaysets), len(data), 'writing', force=True)
        logger.info('SUP 时间轴解析完成，共 %s 条', len(data))
        return data
    except ConversionCancelled:
        raise
    except Exception as exc:
        raise SupParseError(f"解析 SUP 时间轴 '{file_path}' 时出错：{exc}") from exc


def parse_sup_to_srt_structure(file_path, target_language=None, progress_callback=None):
    """返回 [序号, 开始时间, 结束时间, 字幕文本]，不合并重复图像的时间段。"""
    progress = _Progress(progress_callback)
    ocr_cache = {}
    try:
        languages = validate_language_codes(target_language)
        displaysets = _read_displaysets(file_path, progress)
        progress.send(0, len(displaysets), 0, 'ocr_init', force=True)
        engine = SupOcrEngine(languages)
        data = []
        cache_hits = 0
        for index, displayset in enumerate(displaysets):
            check_cancelled()
            try:
                pcs, pds, ods = _segments(displayset)
                if not (pcs and pds and ods):
                    increment('skipped_displaysets')
                    continue
                key = _frame_ocr_key(ods, pds)
                if key in ocr_cache:
                    text = ocr_cache[key]
                    cache_hits += 1
                    increment('frame_cache_hits')
                else:
                    image = _decode_image(ods, pds)
                    try:
                        text = engine.recognize_subtitle_text(image)
                        ocr_cache[key] = text
                    finally:
                        del image
                end_pts = _end_pts(displaysets, index, pcs.pts)
                if text.strip():
                    data.append([
                        str(len(data) + 1), _convert_pgs_timestamp_to_srt(pcs.pts),
                        _convert_pgs_timestamp_to_srt(end_pts), text.strip(),
                    ])
                    logger.debug('提取字幕 %s：%s', len(data), text.strip()[:50])
            except ConversionCancelled:
                raise
            except Exception as exc:
                increment('failed_frames')
                logger.warning('处理字幕帧 %s 失败，已跳过：%s', index, exc)
            finally:
                progress.send(index + 1, len(displaysets), len(data), 'ocr_processing')
        progress.send(len(displaysets), len(displaysets), len(data), 'writing', force=True)
        logger.info('SUP OCR 完成：%s 条字幕，帧缓存命中 %s 次', len(data), cache_hits)
        return data
    except ConversionCancelled:
        raise
    except Exception as exc:
        raise SupParseError(f"解析 SUP 文件 '{file_path}' 时出错：{exc}") from exc
    finally:
        ocr_cache.clear()
