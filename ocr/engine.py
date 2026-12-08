"""SUP 字幕 PP-OCRv6 入口；统一多语识别并保持文本输出契约。"""

import logging
import re
import numpy as np
from PIL import Image

import constants
from exceptions import ConversionCancelled, OcrRecognitionError
from ocr.runtime import check_cancelled, get_reader, increment, measure
from ocr.language_detector import validate_language_codes

logger = logging.getLogger(__name__)


class SupOcrEngine:
    """轻量入口；Reader 和推理会话由当前工作线程的运行时复用。"""

    def __init__(self, language_codes=None):
        self.language_codes = self._validate_language_codes(
            constants.DEFAULT_OCR_LANGUAGES if language_codes is None else language_codes
        )
        try:
            self.reader = get_reader(self.language_codes)
        except (ConversionCancelled, OcrRecognitionError):
            raise
        except Exception as exc:
            raise OcrRecognitionError(f'OCR 引擎初始化失败：{exc}') from exc

    def _validate_language_codes(self, language_codes):
        return validate_language_codes(language_codes)

    def recognize_subtitle_text(self, image_pil):
        check_cancelled()
        increment('ocr_calls')
        try:
            with measure('image_preprocessing'):
                processed_image = self._preprocess_subtitle_image(image_pil)
                image_array = np.ascontiguousarray(np.asarray(processed_image)[:, :, ::-1])
            results = list(self.reader.predict_iter(image_array))
            check_cancelled()
            text = self._postprocess_ocr_results(results)
            if not text:
                increment('empty_ocr_results')
            return text
        except ConversionCancelled:
            raise
        except Exception as exc:
            increment('ocr_failures')
            # 异常不是正常空白图像，不能污染帧去重缓存。
            raise OcrRecognitionError(f'OCR 识别失败：{exc}') from exc

    def _preprocess_subtitle_image(self, image):
        if image.width <= 0 or image.height <= 0:
            raise ValueError('字幕图像尺寸必须大于0')
        if 'A' in image.getbands() or 'transparency' in image.info:
            rgba = image.convert('RGBA')
            background = Image.new('RGB', image.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel('A'))
            return background
        # 缩放与标准化交给官方模型配置，避免重复放大和颜色通道错位。
        return image.convert('RGB')

    def _postprocess_ocr_results(self, results):
        if not results:
            return ''
        items = []
        for result in results:
            texts, scores, polygons = result['rec_texts'], result['rec_scores'], result['rec_polys']
            if not (len(texts) == len(scores) == len(polygons)):
                raise ValueError('OCR 文字、分数与识别框数量不一致')
            for text, score, polygon in zip(texts, scores, polygons):
                if float(score) <= constants.OCR_CONFIDENCE_THRESHOLD or not np.isfinite(score) or not text.strip():
                    continue
                box = np.asarray(polygon)
                if box.ndim != 2 or box.shape[1] != 2 or not box.size or not np.isfinite(box).all():
                    raise ValueError('OCR 识别框数据不合法')
                items.append((float(box[:, 0].min()), float(box[:, 1].min()),
                              float(box[:, 1].max()), text.strip()))
        lines = []
        for item in sorted(items, key=lambda value: (value[1], value[0])):
            for line in lines:
                reference = line[0]
                overlap = min(item[2], reference[2]) - max(item[1], reference[1])
                height = min(item[2] - item[1], reference[2] - reference[1])
                if height > 0 and overlap >= height * constants.OCR_LINE_OVERLAP_RATIO:
                    line.append(item)
                    break
            else:
                lines.append([item])
        texts = [item[3] for line in lines for item in sorted(line, key=lambda value: value[0])]
        return re.sub(r'\s+', ' ', ' '.join(texts).strip())
