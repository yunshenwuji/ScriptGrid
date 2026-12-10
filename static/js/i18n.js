/**
 * 述格 (ScriptGrid) - 国际化模块
 * 管理多语言数据包和语言切换功能
 */

// 语言数据包
const languages = {
    'zh-CN': {
        // 页面标题和主要内容
        pageTitle: '述格 (ScriptGrid)',
        mainHeading: '述格 (ScriptGrid)',
        
        // 表单相关
        fileLabel: '选择字幕文件',
        fileHelp: '支持 .ass, .srt, .xlsx, .sup 格式。',
        conversionLabel: '转换类型',
        selectFile: '请先选择文件',
        selectConversion: '请选择转换类型',
        convertButton: '开始处理',
        
        // 转换选项
        assToSrt: 'ASS 转 SRT (.ass -> .srt)',
        subtitleToExcel: '字幕转表格 (.ass -> .xlsx)',
        srtToExcel: '字幕转表格 (.srt -> .xlsx)',
        xlsxToSrt: '表格转字幕 (.xlsx -> .srt)',
        supToSrt: 'SUP 转 SRT (.sup -> .srt)',
        supToExcel: 'SUP 转表格 (.sup -> .xlsx)',
        
        // 语言选择
        languageLabel: '字幕语言',
        autoDetect: '自动多语识别',
        languageHelp: 'PP-OCRv6 使用同一模型识别50语种，无需指定语言；此列表用于查看支持范围，选择不会限制其他受支持文字。',
        languageAriaLabel: '选择字幕语言',
        
        // 状态消息
        processing: '处理中...',
        processingMessage: '处理中，请稍候...',
        conversionComplete: '转换完成，文件已开始下载。',
        conversionFailed: '转换失败',
        cancelTask: '取消任务',
        taskCancelled: '任务已取消，临时文件已安排清理。',
        cancelFailed: '取消请求失败',
        queuePosition: '正在排队，当前位置：{position}',
        queueFull: '转换队列已满，请稍后重试。',
        serviceUnavailable: '服务暂不可用，请稍后重试。',
        taskExpired: '任务不存在、已下载或已过期。',
        downloadFailed: '下载失败',
        progressDisconnected: '进度连接已断开，后台任务可能仍在运行。',
        progressReconnecting: '进度连接中断，正在重连；后台任务继续运行，也可以取消。',
        partialOcrWarning: '文件已开始下载，但有 {count} 个字幕帧处理失败，请检查输出完整性。',
        subtitleCountValue: '{count} 条',
        unsupportedFile: '不支持的文件类型。',
        selectFileWarning: '请选择一个文件。',
        selectTypeWarning: '请选择转换类型。',
        
        // 页脚内容
        footerDescription: '是一个专为口述影像创作者设计的便捷工具，支持口述稿在 Excel 格式和字幕格式之间的灵活转换。',
        feedbackText: '如果您在使用过程中遇到任何问题或有改进建议，欢迎在',
        githubProject: 'GitHub 项目',
        feedbackSuffix: '中提交 Issue，我们将积极响应并努力解决。',
        donationTitle: '如果喜欢述格，欢迎捐赠',
        donationText: '支付宝或微信扫码请我喝杯咖啡',
        teamWebsiteIntro: '想了解更多无障碍电影相关信息？',
        teamWebsiteFollow: '欢迎关注',
        teamWebsiteLink: '共感无障碍团队官网',
        
        // 语言切换
        langSwitchToEn: 'English',
        conversionAriaLabel: '选择转换类型',
        paymentQrAlt: '支付宝微信收款二维码',
        
        // SUP 转换进度提示
        supProcessing: 'SUP 文件转换中，请耐心等待...',
        supProgress: '正在处理第 {current} / {total} 帧...',
        supComplete: '转换完成！共处理 {count} 条字幕',
        
        // 口述稿自动打轴
        auto_narration_timing: '空白口述稿自动打轴',
        narration_placeholder: '请填写口述文本',
        
        // SUP 转换阶段
        phases: {
            queued: '正在排队...',
            cancelling: '正在取消，请等待当前推理结束...',
            cancelled: '任务已取消',
            writing: '正在写入结果...',
            download: '正在下载结果...',
            error: '任务失败',
            file_parsing: '正在解析SUP文件...',
            ocr_init: '正在初始化OCR引擎...',
            ocr_processing: '正在识别字幕内容...',
            timeline_parsing: '正在解析字幕时间轴...',
            complete: '转换完成！'
        },
        
        // 进度显示标签
        frameProgressLabel: '当前进度',
        subtitleCountLabel: '已识别字幕',
        
        // 页面关闭确认消息
        pageCloseConfirm: '正在进行文件转换。离开页面只会断开进度连接，SUP 后台任务不会自动取消；如需停止，请先点击取消任务。确定要离开吗？',

        // 更新日志
        changelogTitle: '更新日志',
        changelogClose: '关闭',
        changelogNew: '新增',
        changelogImproved: '优化',
        changelogFixed: '修复',
        changelogLatest: '最新',
        changelogLoading: '加载中...',
        changelogError: '加载更新日志失败，请稍后重试',
        changelogEmpty: '暂无更新日志',
        changelogViewBtn: '查看更新日志',
        changelogGotIt: '我知道了',

        // 使用说明
        usageTitle: '使用说明',
        usageViewBtn: '使用说明',
        usageClose: '关闭',
        usageLoading: '加载中...',
        usageError: '加载使用说明失败，请稍后重试',

        // 转换类型动态提示（key 对应转换类型 value）
        hint_ass_to_srt: '将 .ass 字幕转换为通用的 .srt 格式。',
        hint_subtitle_to_excel: '导出为含「序号 / 开始时间 / 结束时间 / 字幕内容」四列的 Excel 表格，便于校对编辑。',
        hint_xlsx_to_srt: '将表格转换回 .srt 字幕；首行表头需为「序号 / 开始时间 / 结束时间 / 字幕内容」。',
        hint_sup_to_srt: '通过 PP-OCRv6 统一多语识别 SUP 图像字幕并生成 .srt。',
        hint_sup_to_excel: '通过 PP-OCRv6 统一多语识别 SUP 图像字幕并导出为 Excel 表格。',
        hint_auto_narration_timing: '在对白空隙自动生成带占位文本的口述稿条目（间隔 500ms，最短 1s，超 30s 等分）。',

        // 口述稿智能检查
        narration_check: '口述稿智能检查',
        hint_narration_check: '按预设检查点检查口述稿并生成检查报告；提供对白字幕后会额外检查重叠、间隔与内容重复。',
        dialogueFileLabel: '对白字幕（可选）',
        dialogueFileHelp: '可选。提供后会额外检查口述稿与对白的重叠、间隔与内容重复。',
        checkFailed: '检查失败',
        checkComplete: '检查完成，报告已生成。',
        checkExportFailed: '报告下载失败',
        checkExportComplete: '检查报告已开始下载。',
        checkReportUnavailable: '报告面板加载失败，请刷新页面后重试。',
        checkReportTitle: '口述稿检查报告',
        checkReportDownload: '下载报告 (.xlsx)',
        checkSummaryTotal: '口述稿条目',
        checkSummaryError: '错误',
        checkSummaryWarning: '警告',
        checkSummaryInfo: '提示',
        checkSummarySkipped: '未执行的检查项（未提供对白字幕）',
        checkSummaryDialogueIgnored: '对白中有 {count} 条时间码无法解析，已忽略。',
        checkNoIssue: '未发现问题。',
        checkTablePosition: '位置',
        checkTableIndex: '序号',
        checkTableTime: '时间',
        checkTableSeverity: '级别',
        checkTableRule: '规则',
        checkTableMessage: '问题说明',
        checkTableSuggestion: '建议修改',

        // 功能 tab
        tabConvert: '口述稿格式转换',
        tabTiming: '空白口述稿自动打轴',
        tabCheck: '口述稿智能检查',
        fileLabelTiming: '选择对白字幕文件',
        fileHelpTiming: '支持 .srt, .ass, .sup 格式。',
        fileLabelCheck: '选择口述稿文件',
        fileHelpCheck: '支持 .ass, .srt, .xlsx 格式，需带时间轴。'
    },

    'en': {
        // 页面标题和主要内容
        pageTitle: 'ScriptGrid',
        mainHeading: 'ScriptGrid',
        
        // 表单相关
        fileLabel: 'Select Subtitle File',
        fileHelp: 'Supports .ass, .srt, .xlsx, .sup formats.',
        conversionLabel: 'Conversion Type',
        selectFile: 'Please select a file first',
        selectConversion: 'Please select conversion type',
        convertButton: 'Start Processing',
        
        // 转换选项
        assToSrt: 'ASS to SRT (.ass -> .srt)',
        subtitleToExcel: 'Subtitle to Excel (.ass -> .xlsx)',
        srtToExcel: 'Subtitle to Excel (.srt -> .xlsx)',
        xlsxToSrt: 'Excel to Subtitle (.xlsx -> .srt)',
        supToSrt: 'SUP to SRT (.sup -> .srt)',
        supToExcel: 'SUP to Excel (.sup -> .xlsx)',
        
        // 语言选择
        languageLabel: 'Subtitle Language',
        autoDetect: 'Automatic Multilingual OCR',
        languageHelp: 'PP-OCRv6 uses one model for 50 languages. No language selection is needed; this list shows supported languages and does not restrict other supported text.',
        languageAriaLabel: 'Select Subtitle Language',
        
        // 状态消息
        processing: 'Processing...',
        processingMessage: 'Processing, please wait...',
        conversionComplete: 'Conversion completed, file download started.',
        conversionFailed: 'Conversion failed',
        cancelTask: 'Cancel Task',
        taskCancelled: 'Task cancelled. Temporary file cleanup has been scheduled.',
        cancelFailed: 'Cancellation request failed',
        queuePosition: 'Waiting in queue. Position: {position}',
        queueFull: 'The conversion queue is full. Please try again later.',
        serviceUnavailable: 'The service is temporarily unavailable. Please try again later.',
        taskExpired: 'The task does not exist, has been downloaded, or has expired.',
        downloadFailed: 'Download failed',
        progressDisconnected: 'The progress connection has closed. The background task may still be running.',
        progressReconnecting: 'Reconnecting to progress updates. The task is still running and can be cancelled.',
        partialOcrWarning: 'Download started, but {count} subtitle frames failed. Please check the output for missing text.',
        subtitleCountValue: '{count} items',
        unsupportedFile: 'Unsupported file type.',
        selectFileWarning: 'Please select a file.',
        selectTypeWarning: 'Please select conversion type.',
        
        // 页脚内容
        footerDescription: 'is a convenient tool designed for audio description creators, supporting flexible conversion between Excel format and subtitle format for descriptive scripts.',
        feedbackText: 'If you encounter any issues or have suggestions for improvement, please submit an Issue in the',
        githubProject: 'GitHub project',
        feedbackSuffix: ', and we will respond actively and work to resolve them.',
        donationTitle: 'If you like ScriptGrid, donations are welcome',
        donationText: 'Scan with Alipay or WeChat to buy me a coffee',
        teamWebsiteIntro: 'Want to learn more about accessible cinema?',
        teamWebsiteFollow: 'Visit the',
        teamWebsiteLink: 'Gonggan Accessibility Team Official Website',
        
        // 语言切换
        langSwitchToCn: '中文',
        conversionAriaLabel: 'Select Conversion Type',
        paymentQrAlt: 'Alipay and WeChat Payment QR Code',
        
        // SUP 转换进度提示
        supProcessing: 'Converting SUP file, please wait...',
        supProgress: 'Processing frame {current} / {total}...',
        supComplete: 'Conversion complete! Processed {count} subtitles',
        
        // Auto narration timing
        auto_narration_timing: 'Auto Narration Timing',
        narration_placeholder: 'Please enter narration text',
        
        // SUP 转换阶段
        phases: {
            queued: 'Waiting in queue...',
            cancelling: 'Cancelling after the current inference finishes...',
            cancelled: 'Task cancelled',
            writing: 'Writing output...',
            download: 'Downloading output...',
            error: 'Task failed',
            file_parsing: 'Parsing SUP file...',
            ocr_init: 'Initializing OCR engine...',
            ocr_processing: 'Recognizing subtitle content...',
            timeline_parsing: 'Parsing subtitle timeline...',
            complete: 'Conversion complete!'
        },
        
        // 进度显示标签
        frameProgressLabel: 'Current Progress',
        subtitleCountLabel: 'Recognized Subtitles',
        
        // 页面关闭确认消息
        pageCloseConfirm: 'Conversion is in progress. Leaving disconnects progress updates but does not cancel the SUP background task. To stop it, click Cancel Task first. Leave this page?',

        // 更新日志
        changelogTitle: 'Changelog',
        changelogClose: 'Close',
        changelogNew: 'New',
        changelogImproved: 'Improved',
        changelogFixed: 'Fixed',
        changelogLatest: 'Latest',
        changelogLoading: 'Loading...',
        changelogError: 'Failed to load changelog, please try again later',
        changelogEmpty: 'No changelog entries',
        changelogViewBtn: 'View Changelog',
        changelogGotIt: 'Got it',

        // 使用说明
        usageTitle: 'User Guide',
        usageViewBtn: 'User Guide',
        usageClose: 'Close',
        usageLoading: 'Loading...',
        usageError: 'Failed to load the user guide, please try again later',

        // Conversion-type contextual hints (key matches conversion type value)
        hint_ass_to_srt: 'Convert .ass subtitles into the universal .srt format.',
        hint_subtitle_to_excel: 'Export to an Excel sheet with four columns (Index / Start Time / End Time / Text) for easy proofreading.',
        hint_xlsx_to_srt: 'Convert the spreadsheet back into .srt; the header row must be Index / Start Time / End Time / Text.',
        hint_sup_to_srt: 'Recognize SUP image subtitles with unified multilingual PP-OCRv6 and generate .srt.',
        hint_sup_to_excel: 'Recognize SUP image subtitles with unified multilingual PP-OCRv6 and export to Excel.',
        hint_auto_narration_timing: 'Auto-create placeholder narration entries in the gaps between dialogue (500ms gap, min 1s, split above 30s).',

        // Narration check
        narration_check: 'Narration Check',
        hint_narration_check: 'Check the narration script against preset rules and generate a report; add a dialogue subtitle to also check overlap, gaps and repeated content.',
        dialogueFileLabel: 'Dialogue Subtitle (optional)',
        dialogueFileHelp: 'Optional. When provided, the check also covers overlap, gaps and repeated content against the dialogue.',
        checkFailed: 'Check failed',
        checkComplete: 'Check completed, the report is ready.',
        checkExportFailed: 'Failed to download the report',
        checkExportComplete: 'The check report download has started.',
        checkReportUnavailable: 'The report panel failed to load. Please refresh the page and try again.',
        checkReportTitle: 'Narration Check Report',
        checkReportDownload: 'Download Report (.xlsx)',
        checkSummaryTotal: 'Narration entries',
        checkSummaryError: 'Errors',
        checkSummaryWarning: 'Warnings',
        checkSummaryInfo: 'Infos',
        checkSummarySkipped: 'Rules not run (no dialogue subtitle provided)',
        checkSummaryDialogueIgnored: '{count} dialogue entries were ignored because their timecode could not be parsed.',
        checkNoIssue: 'No issues found.',
        checkTablePosition: 'Position',
        checkTableIndex: 'Index',
        checkTableTime: 'Time',
        checkTableSeverity: 'Severity',
        checkTableRule: 'Rule',
        checkTableMessage: 'Message',
        checkTableSuggestion: 'Suggestion',

        // Feature tabs
        tabConvert: 'Narration Format Conversion',
        tabTiming: 'Auto Narration Timing',
        tabCheck: 'Narration Check',
        fileLabelTiming: 'Select Dialogue Subtitle File',
        fileHelpTiming: 'Supports .srt, .ass, .sup formats.',
        fileLabelCheck: 'Select Narration File',
        fileHelpCheck: 'Supports .ass, .srt, .xlsx formats; a timeline is required.'
    }
};

/**
 * 语言管理类
 */
class LanguageManager {
    constructor() {
        this.currentLang = this.getStoredLanguage() || 'zh-CN';
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.updateLanguage(this.currentLang);
        // 确保在初始化后更新语言选项
        setTimeout(() => {
            if (typeof updateLanguageOptions === 'function') {
                updateLanguageOptions();
            }
        }, 100);
    }
    
    getStoredLanguage() {
        return localStorage.getItem('scriptgrid-language');
    }
    
    setStoredLanguage(lang) {
        localStorage.setItem('scriptgrid-language', lang);
    }
    
    bindEvents() {
        const langSwitchBtn = document.getElementById('langSwitchBtn');
        if (langSwitchBtn) {
            langSwitchBtn.addEventListener('click', () => {
                this.switchLanguage();
            });
        }
    }
    
    switchLanguage() {
        const newLang = this.currentLang === 'zh-CN' ? 'en' : 'zh-CN';
        this.updateLanguage(newLang);
    }
    
    updateLanguage(lang) {
        this.currentLang = lang;
        this.setStoredLanguage(lang);
        
        // 更新HTML lang属性
        document.documentElement.lang = lang;
        
        // 更新页面标题
        document.title = languages[lang].pageTitle;
        
        // 更新所有带有data-i18n属性的元素
        this.updateElements();
        
        // 更新转换选项（如果有文件已选择）
        this.updateConversionOptionsText();
        
        // 更新语言切换按钮
        this.updateSwitchButton();
        
        // 更新语言选择框选项
        if (typeof updateLanguageOptions === 'function') {
            updateLanguageOptions();
        }
        
        // 通知更新日志查看器语言已切换
        if (typeof changelogViewer !== 'undefined' && changelogViewer) {
            changelogViewer.onLanguageChange();
        }

        // 通知使用说明查看器语言已切换
        if (typeof usageGuideViewer !== 'undefined' && usageGuideViewer) {
            usageGuideViewer.onLanguageChange();
        }

        // 通知检查报告查看器语言已切换
        if (typeof checkReportViewer !== 'undefined' && checkReportViewer) {
            checkReportViewer.onLanguageChange();
        }

        // 刷新转换类型动态提示与尚未收到下一条 SSE 的任务状态。
        if (typeof updateConversionHint === 'function') {
            updateConversionHint();
        }
        if (typeof refreshSupProgressLanguage === 'function') {
            refreshSupProgressLanguage(this);
        }

        // 按当前功能 tab 重新应用上传区文案
        if (typeof applyTabTexts === 'function') {
            applyTabTexts();
        }
    }
    
    updateElements() {
        const elements = document.querySelectorAll('[data-i18n]');
        elements.forEach(element => {
            const key = element.getAttribute('data-i18n');
            if (languages[this.currentLang][key]) {
                element.textContent = languages[this.currentLang][key];
            }
        });
        
        // 更新aria-label属性
        const ariaElements = document.querySelectorAll('[data-i18n-aria]');
        ariaElements.forEach(element => {
            const key = element.getAttribute('data-i18n-aria');
            if (languages[this.currentLang][key]) {
                element.setAttribute('aria-label', languages[this.currentLang][key]);
            }
        });
        
        // 更新title属性
        const titleElements = document.querySelectorAll('[data-i18n-title]');
        titleElements.forEach(element => {
            const key = element.getAttribute('data-i18n-title');
            if (languages[this.currentLang][key]) {
                element.setAttribute('title', languages[this.currentLang][key]);
            }
        });
        
        // 更新alt属性
        const altElements = document.querySelectorAll('[data-i18n-alt]');
        altElements.forEach(element => {
            const key = element.getAttribute('data-i18n-alt');
            if (languages[this.currentLang][key]) {
                element.setAttribute('alt', languages[this.currentLang][key]);
            }
        });
    }
    
    updateConversionOptionsText() {
        const conversionTypeSelect = document.getElementById('conversionType');
        if (conversionTypeSelect) {
            const selectedValue = conversionTypeSelect.value;
            
            // 更新默认选项文本
            const defaultOption = conversionTypeSelect.querySelector('option[value=""]');
            if (defaultOption) {
                defaultOption.textContent = selectedValue === '' ? 
                    languages[this.currentLang].selectFile : 
                    languages[this.currentLang].selectConversion;
            }
            
            // 更新其他选项的文本
            this.updateConversionOptionTexts();
        }
    }
    
    updateConversionOptionTexts() {
        const conversionTypeSelect = document.getElementById('conversionType');
        if (!conversionTypeSelect) return;
        
        const options = conversionTypeSelect.querySelectorAll('option[value]:not([value=""])');
        options.forEach(option => {
            const value = option.value;
            let textKey = '';
            
            switch(value) {
                case 'ass_to_srt':
                    textKey = 'assToSrt';
                    break;
                case 'subtitle_to_excel':
                    textKey = option.textContent.includes('.ass') ? 'subtitleToExcel' : 'srtToExcel';
                    break;
                case 'xlsx_to_srt':
                    textKey = 'xlsxToSrt';
                    break;
                case 'sup_to_srt':
                    textKey = 'supToSrt';
                    break;
                case 'sup_to_excel':
                    textKey = 'supToExcel';
                    break;
                case 'auto_narration_timing':
                    textKey = 'auto_narration_timing';
                    break;
                case 'narration_check':
                    textKey = 'narration_check';
                    break;
            }
            
            if (textKey && languages[this.currentLang][textKey]) {
                option.textContent = languages[this.currentLang][textKey];
            }
        });
    }
    
    updateSwitchButton() {
        const langSwitchBtn = document.getElementById('langSwitchBtn');
        const langSwitchText = document.getElementById('langSwitchText');
        
        if (langSwitchBtn && langSwitchText) {
            const targetLangText = this.currentLang === 'zh-CN' ? 
                languages[this.currentLang].langSwitchToEn : 
                languages[this.currentLang].langSwitchToCn;
            
            // 更新按钮文本
            langSwitchText.textContent = targetLangText;
            
            // 更新aria-label和title属性
            langSwitchBtn.setAttribute('aria-label', targetLangText);
            langSwitchBtn.setAttribute('title', targetLangText);
        }
    }
    
    // 获取当前语言的文本
    getText(key) {
        return languages[this.currentLang][key] || key;
    }
}
