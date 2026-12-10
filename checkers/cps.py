# -*- coding: utf-8 -*-
"""
字秒数统计。

字秒数是 Aegisub 中的概念，即单位时长内念出的字数。这里采用「朗读音节」口径：
汉字计 1；连续拉丁字母串按音节估算；数字逐位计 1；标点与空格不计。
中英文混排逐段折算后相加，因此中文与英文可以共用同一组阈值。
"""

import re

# 汉字、日文假名与韩文音节，均为一字一音节
_CJK_PATTERN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]')
_LATIN_WORD_PATTERN = re.compile(r'[A-Za-z]+')
_DIGIT_PATTERN = re.compile(r'\d')
_VOWELS = 'aeiouy'


def _estimate_word_syllables(word: str) -> int:
    """
    估算单个英文单词的音节数。

    采用常见的启发式规则：统计连续元音组的数量，词尾不发音的 e 不计，
    三个字母以内的单词按一个音节处理，结果最少为 1。

    :param word: 纯拉丁字母单词。
    :return: 估算的音节数。
    """
    letters = word.lower()
    if len(letters) <= 3:
        return 1
    # 词尾 e 通常不发音，但 -le 结尾（如 table）保留
    if letters.endswith('e') and not letters.endswith('le'):
        letters = letters[:-1]
    count = 0
    previous_is_vowel = False
    for char in letters:
        is_vowel = char in _VOWELS
        if is_vowel and not previous_is_vowel:
            count += 1
        previous_is_vowel = is_vowel
    return max(1, count)


def count_syllables(text: str) -> int:
    """
    统计文本的朗读音节数。

    :param text: 待统计文本。
    :return: 折算后的音节数，标点与空格不计入。
    """
    if not text:
        return 0
    total = len(_CJK_PATTERN.findall(text))
    total += sum(_estimate_word_syllables(word) for word in _LATIN_WORD_PATTERN.findall(text))
    total += len(_DIGIT_PATTERN.findall(text))
    return total


def characters_per_second(text: str, duration_ms):
    """
    计算字秒数（音节/秒）。

    :param text: 字幕文本。
    :param duration_ms: 持续时间（毫秒）。
    :return: 字秒数；时长无效时返回 None。
    """
    if not duration_ms or duration_ms <= 0:
        return None
    return count_syllables(text) / (duration_ms / 1000)
