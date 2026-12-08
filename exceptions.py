"""
自定义异常类模块
用于定义项目中特定的异常，以便更精确地处理错误。
"""

class SubtitleConverterError(Exception):
    """字幕转换器基础异常类"""
    pass

class ParseError(SubtitleConverterError):
    """解析文件时发生的错误"""
    pass

class WriteError(SubtitleConverterError):
    """写入文件时发生的错误"""
    pass

class ConversionError(SubtitleConverterError):
    """转换过程中发生的通用错误"""
    pass

# SUP PGS 相关异常类
class SupParseError(ParseError):
    """SUP文件解析错误"""
    pass

class OcrRecognitionError(ParseError):
    """PP-OCRv6 初始化或识别过程中发生的错误。"""
    pass

class ConversionCancelled(SubtitleConverterError):
    """协作取消信号，不能作为坏帧或识别失败吞掉。"""


class TaskQueueFull(SubtitleConverterError):
    """后台转换任务已达到准入上限。"""