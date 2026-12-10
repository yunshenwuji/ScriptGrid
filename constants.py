"""
常量定义模块
用于存储项目中使用的各种常量，便于统一管理和维护。
"""

# --- Excel 表头 ---
EXCEL_HEADERS = ["序号", "开始时间", "结束时间", "字幕内容"]
EXCEL_SHEET_NAME = "Sheet1"

# --- SRT 格式相关 ---
# SRT块由序号、时间码、文本和一个空行组成

# --- 错误与提示信息 ---
MSG_WARNING_UNSUPPORTED_FORMAT = "格式不支持"
MSG_WARNING_NO_DATA_PARSED = "解析失败"
MSG_WARNING_NO_DATA_PARSED_DETAIL_SUBTITLE = "未能从文件中提取任何有效的字幕数据。"
MSG_WARNING_NO_DATA_PARSED_DETAIL_ASS = "未能从 ASS 文件中提取任何有效的字幕数据。"
MSG_WARNING_NO_DATA_PARSED_DETAIL_XLSX = "未能从 Excel 文件中提取任何有效的字幕数据。请检查文件格式和表头。"
MSG_WARNING_INCORRECT_HEADER = "Excel 文件表头不正确。期望: {expected}, 实际: {actual}"

MSG_ERROR_PROCESSING = "发生错误"
MSG_ERROR_PROCESSING_DETAIL_SUBTITLE = "处理文件时发生错误: \n{error}"
MSG_ERROR_PROCESSING_DETAIL_ASS = "处理 ASS 文件时发生错误: \n{error}"
MSG_ERROR_PROCESSING_DETAIL_XLSX = "处理 Excel 文件时发生错误: \n{error}"
MSG_ERROR_PARSING_XLSX = "解析 Excel 文件时出错: {error}"
MSG_ERROR_WRITING_SRT = "写入 SRT 文件时出错: {error}"

# --- 口述稿自动打轴相关 ---
NARRATION_GAP_MS = 500            # 口述稿与前后对白之间的最小间隔（毫秒）
NARRATION_SPLIT_GAP_MS = 500      # 超长段拆分后相邻子段之间的间隔（毫秒）
NARRATION_MIN_DURATION_MS = 1000  # 单条口述稿的最短持续时间（毫秒）
NARRATION_MAX_DURATION_MS = 30000 # 单条口述稿的最长持续时间（毫秒），超过则等分拆分
MSG_ERROR_NARRATION_OVERLAP = "字幕时间轴存在重叠或乱序，无法生成口述稿。请检查输入的字幕文件。"

# --- 口述稿智能检查相关 ---
CHECK_CPS_MIN = 3.0              # 字秒数下限（音节/秒），低于该值给出提示
CHECK_CPS_MAX = 5.5              # 字秒数上限（音节/秒），高于该值给出警告
CHECK_DIALOGUE_SIMILARITY = 0.6  # 口述稿与对白文本的相似度阈值，达到即视为复述对白
# 打轴功能输出的占位文案，检查时视为未填写；集合固定，不支持自定义。
CHECK_PLACEHOLDER_TEXTS = ("请填写口述文本", "Please enter narration text")
# 口述稿与对白字幕均支持的三种输入格式。
CHECK_ALLOWED_EXTENSIONS = ('.srt', '.ass', '.xlsx')

# --- SUP PGS 转换相关 ---
MSG_WARNING_NO_DATA_PARSED_DETAIL_SUP = "未能从 SUP 文件中提取任何有效的字幕数据。"
MSG_ERROR_PROCESSING_DETAIL_SUP = "处理 SUP 文件时发生错误: \n{error}"
MSG_ERROR_PARSING_SUP = "解析 SUP 文件时出错: {error}"
MSG_ERROR_OCR_RECOGNITION = "OCR 识别错误: {error}"
MSG_INFO_SUCCESS_DETAIL_SUP_TO_SRT = "SUP 转 SRT 完成！\n文件已保存至:\n{path}"
MSG_INFO_SUCCESS_DETAIL_SUP_TO_EXCEL = "SUP 转表格完成！\n文件已保存至:\n{path}"
MSG_INFO_OCR_PROCESSING = "OCR识别中，请耐心等待..."

# OCR 相关常量
DEFAULT_OCR_LANGUAGES = ['auto']  # PP-OCRv6 统一多语识别，无需先判断语言
OCR_MODEL_DIRECTORY = "models/ppocrv6"
OCR_DESKTOP_MODEL_TIER = 'medium'
OCR_LOW_MEMORY_MODEL_TIER = 'medium'
OCR_RECOGNITION_BATCH_SIZE = 1
OCR_LINE_OVERLAP_RATIO = 0.5

# OCR 资源与任务生命周期的保守默认值；可通过 SCRIPTGRID_OCR_* 环境变量覆盖。
OCR_DEFAULT_PROFILE = 'desktop'
OCR_DEFAULT_BACKEND = 'cpu'
OCR_DEFAULT_LOG_LEVEL = 'INFO'
OCR_DESKTOP_IDLE_RELEASE_SECONDS = 0
OCR_DESKTOP_THREADS = 4
OCR_LOW_MEMORY_THREADS = 2
OCR_DEFAULT_WORKERS = 1
OCR_DEFAULT_QUEUE_SIZE = 2
OCR_CONFIDENCE_THRESHOLD = 0.5
OCR_PROGRESS_INTERVAL = 0.5
OCR_SSE_HEARTBEAT_SECONDS = 15
OCR_RESULT_TTL_SECONDS = 3600
OCR_CLEANUP_INTERVAL_SECONDS = 60
OCR_IDLE_RELEASE_SECONDS = 600
OCR_WORKER_POLL_SECONDS = 1
OCR_DEFAULT_DEVICE_ID = 0
PGS_SEGMENT_HEADER_SIZE = 13
UPLOAD_COPY_CHUNK_SIZE = 1024 * 1024
MSG_ERROR_TASK_CANCELLED = '转换任务已取消。'
MSG_ERROR_QUEUE_FULL = '转换队列已满，请稍后重试。'
MSG_ERROR_TASK_NOT_FOUND = '任务不存在或已过期。'
MSG_ERROR_TASK_NOT_COMPLETE = '任务尚未完成。'
MSG_ERROR_SERVICE_STOPPING = '服务正在关闭，请稍后重试。'
MSG_WARNING_PARTIAL_OCR = '部分字幕帧处理失败，请检查输出完整性。'

MSG_INFO_SUCCESS = "成功"
MSG_INFO_SUCCESS_DETAIL_TO_EXCEL = "转换完成！\n文件已保存至:\n{path}"
MSG_INFO_SUCCESS_DETAIL_ASS_TO_SRT = "ASS 转 SRT 完成！\n文件已保存至:\n{path}"
MSG_INFO_SUCCESS_DETAIL_XLSX_TO_SRT = "表格转字幕完成！\n文件已保存至:\n{path}"

# PP-OCRv6 small/medium 官方50语种；德法语别名与帕利语不重复计入。
# 来源：PaddleOCR v3.8.0 的 _PPOCRV6_LANGS；语言选择不限制统一模型字符集。
_OCR_LANGUAGE_NAMES = {
    'ch_sim': ('简体中文', 'Simplified Chinese'),
    'ch_tra': ('繁体中文', 'Traditional Chinese'),
    'en': ('英语', 'English'),
    'ja': ('日语', 'Japanese'),
    'af': ('南非荷兰语', 'Afrikaans'),
    'az': ('阿塞拜疆语', 'Azerbaijani'),
    'bs': ('波斯尼亚语', 'Bosnian'),
    'cs': ('捷克语', 'Czech'),
    'cy': ('威尔士语', 'Welsh'),
    'da': ('丹麦语', 'Danish'),
    'de': ('德语', 'German'),
    'es': ('西班牙语', 'Spanish'),
    'et': ('爱沙尼亚语', 'Estonian'),
    'fr': ('法语', 'French'),
    'ga': ('爱尔兰语', 'Irish'),
    'hr': ('克罗地亚语', 'Croatian'),
    'hu': ('匈牙利语', 'Hungarian'),
    'id': ('印度尼西亚语', 'Indonesian'),
    'is': ('冰岛语', 'Icelandic'),
    'it': ('意大利语', 'Italian'),
    'ku': ('库尔德语（拉丁字母）', 'Kurdish (Latin)'),
    'la': ('拉丁语', 'Latin'),
    'lt': ('立陶宛语', 'Lithuanian'),
    'lv': ('拉脱维亚语', 'Latvian'),
    'mi': ('毛利语', 'Maori'),
    'ms': ('马来语', 'Malay'),
    'mt': ('马耳他语', 'Maltese'),
    'nl': ('荷兰语', 'Dutch'),
    'no': ('挪威语', 'Norwegian'),
    'oc': ('奥克语', 'Occitan'),
    'pl': ('波兰语', 'Polish'),
    'pt': ('葡萄牙语', 'Portuguese'),
    'ro': ('罗马尼亚语', 'Romanian'),
    'rs_latin': ('塞尔维亚语（拉丁字母）', 'Serbian (Latin)'),
    'sk': ('斯洛伐克语', 'Slovak'),
    'sl': ('斯洛文尼亚语', 'Slovenian'),
    'sq': ('阿尔巴尼亚语', 'Albanian'),
    'sv': ('瑞典语', 'Swedish'),
    'sw': ('斯瓦希里语', 'Swahili'),
    'tl': ('他加禄语', 'Tagalog'),
    'tr': ('土耳其语', 'Turkish'),
    'uz': ('乌兹别克语（拉丁字母）', 'Uzbek (Latin)'),
    'vi': ('越南语', 'Vietnamese'),
    'fi': ('芬兰语', 'Finnish'),
    'eu': ('巴斯克语', 'Basque'),
    'gl': ('加利西亚语', 'Galician'),
    'lb': ('卢森堡语', 'Luxembourgish'),
    'rm': ('罗曼什语', 'Romansh'),
    'ca': ('加泰罗尼亚语', 'Catalan'),
    'qu': ('克丘亚语', 'Quechua'),
}
SUPPORTED_LANGUAGES = {'auto': '自动多语识别', **{code: names[0] for code, names in _OCR_LANGUAGE_NAMES.items()}}
SUPPORTED_LANGUAGES_EN = {'auto': 'Automatic Multilingual OCR', **{code: names[1] for code, names in _OCR_LANGUAGE_NAMES.items()}}
OCR_LANGUAGE_ALIASES = {'ch': 'ch_sim', 'chinese_cht': 'ch_tra', 'japan': 'ja', 'french': 'fr', 'german': 'de'}