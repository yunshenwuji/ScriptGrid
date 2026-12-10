/**
 * 述格 (ScriptGrid) - 主应用模块
 * 负责应用初始化、事件绑定和核心业务逻辑
 */

// 全局变量
let languageManager;
let taskStateManager;
let pageCloseHandler;
let changelogViewer;
let usageGuideViewer;
let checkReportViewer;
let supportedLanguages = {};

// DOM元素
let fileInput, conversionTypeSelect, convertButton, form, messageArea, loadingIndicator;
let languageSelectionContainer, targetLanguageSelect;
let dialogueFileInput, dialogueFileContainer;
let conversionTypeContainer, fileLabelEl, fileHelpEl, tabButtons = [];
let fileExtension = '';

// 功能 tab：三个功能共用同一套表单，切换 tab 时重置
const TAB_STORAGE_KEY = 'scriptgrid-tab';
const TAB_BUTTON_IDS = { convert: 'tabConvert', timing: 'tabTiming', check: 'tabCheck' };
const TAB_LABEL_KEYS = { convert: 'fileLabel', timing: 'fileLabelTiming', check: 'fileLabelCheck' };
const TAB_HELP_KEYS = { convert: 'fileHelp', timing: 'fileHelpTiming', check: 'fileHelpCheck' };
const TAB_ACCEPT = {
    convert: '.ass,.srt,.xlsx,.sup',
    timing: '.srt,.ass,.sup',
    check: '.srt,.ass,.xlsx'
};
const TAB_ALLOWED_EXTENSIONS = {
    convert: ['.ass', '.srt', '.xlsx', '.sup'],
    timing: ['.srt', '.ass', '.sup'],
    check: ['.srt', '.ass', '.xlsx']
};
// 打轴与检查 tab 只有一种功能，转换类型由 tab 固定
const TAB_FIXED_CONVERSION = { timing: 'auto_narration_timing', check: 'narration_check' };
let currentTab = 'convert';

/**
 * 初始化应用
 */
function initializeApp() {
    // 获取DOM元素
    fileInput = document.getElementById('subtitleFile');
    conversionTypeSelect = document.getElementById('conversionType');
    convertButton = document.getElementById('convertBtn');
    form = document.getElementById('converterForm');
    messageArea = document.getElementById('messageArea');
    loadingIndicator = document.getElementById('loadingIndicator');
    languageSelectionContainer = document.getElementById('languageSelectionContainer');
    targetLanguageSelect = document.getElementById('targetLanguage');
    dialogueFileInput = document.getElementById('dialogueFile');
    dialogueFileContainer = document.getElementById('dialogueFileContainer');
    conversionTypeContainer = document.getElementById('conversionTypeContainer');
    fileLabelEl = document.getElementById('fileLabel');
    fileHelpEl = document.getElementById('fileHelp');
    tabButtons = Array.from(document.querySelectorAll('#featureTabs [role="tab"]'));
    
    // 初始化语言管理器
    languageManager = new LanguageManager();
    
    // 初始化任务状态管理器
    taskStateManager = new TaskStateManager();
    
    // 初始化页面关闭确认处理器
    pageCloseHandler = new PageCloseHandler(taskStateManager, languageManager);
    pageCloseHandler.initialize();
    
    // 初始化更新日志查看器（优雅降级：模块加载失败不影响核心功能）
    if (typeof ChangelogViewer !== 'undefined') {
        try {
            changelogViewer = new ChangelogViewer(languageManager);
            changelogViewer.init();
        } catch (e) {
            console.warn('更新日志模块初始化失败，应用将继续运行:', e);
            changelogViewer = null;
        }
    }

    // 初始化使用说明查看器（优雅降级：模块加载失败不影响核心功能）
    if (typeof UsageGuideViewer !== 'undefined') {
        try {
            usageGuideViewer = new UsageGuideViewer(languageManager);
            usageGuideViewer.init();
        } catch (e) {
            console.warn('使用说明模块初始化失败，应用将继续运行:', e);
            usageGuideViewer = null;
        }
    }
    
    // 初始化口述稿检查报告查看器（优雅降级：模块加载失败不影响核心功能）
    if (typeof CheckReportViewer !== 'undefined') {
        try {
            checkReportViewer = new CheckReportViewer(languageManager);
            checkReportViewer.init();
            checkReportViewer.onDownload = downloadCheckReport;
            checkReportViewer.onRefreshRequest = refreshCheckReport;
        } catch (e) {
            console.warn('检查报告模块初始化失败，应用将继续运行:', e);
            checkReportViewer = null;
        }
    }

    // 绑定事件监听器
    bindEventListeners();

    // 初始化功能 tab 并恢复上次选择
    initTabs();
    
    // 加载支持的语言列表
    loadSupportedLanguages();
}

/**
 * 绑定事件监听器
 */
function bindEventListeners() {
    const cancelButton = document.getElementById('cancelConversionBtn');
    if (cancelButton) cancelButton.addEventListener('click', cancelCurrentConversion);

    // 文件选择事件监听器
    fileInput.addEventListener('change', function () {
        const file = this.files[0];
        hideMessage();

        if (!file) {
            resetConverterState();
            return;
        }

        const fileName = file.name;
        fileExtension = fileName.substring(fileName.lastIndexOf('.')).toLowerCase();

        if (!isExtensionAllowed(fileExtension)) {
            resetConverterState();
            showMessage(languageManager.getText('unsupportedFile'), 'warning');
            return;
        }

        if (currentTab === 'convert') {
            populateConversionOptions();
        }
        convertButton.disabled = false;
        updateConversionHint();
    });

    // 转换类型变更时更新动态提示
    conversionTypeSelect.addEventListener('change', updateConversionHint);

    // 表单提交事件监听器
    form.addEventListener('submit', async function (e) {
        e.preventDefault();

        const file = fileInput.files[0];
        const conversionType = getEffectiveConversionType();

        if (!file) {
            showMessage(languageManager.getText('selectFileWarning'), 'warning');
            return;
        }

        if (!conversionType) {
            showMessage(languageManager.getText('selectTypeWarning'), 'warning');
            return;
        }

        // 口述稿智能检查走独立接口，不进入转换任务队列
        if (conversionType === 'narration_check') {
            await submitNarrationCheck(file);
            return;
        }

        // 启动任务状态管理
        const isSupConversion = conversionType.startsWith('sup_') || 
                               (fileExtension === '.sup' && conversionType === 'auto_narration_timing');
        const taskType = isSupConversion ? 'sup_conversion' : 'general_conversion';
        taskStateManager.startTask(taskType);
        console.log('开始转换任务:', taskType);

        // 准备FormData用于文件上传
        const formData = new FormData();
        formData.append('file', file);
        formData.append('conversion_type', conversionType);
        
        // 如果是SUP转换，添加语言参数
        if (isSupConversion) {
            const targetLanguage = targetLanguageSelect.value || 'auto';
            formData.append('target_language', targetLanguage);
        }
        
        // 当转换类型为 auto_narration_timing 时，传递占位符文本
        if (conversionType === 'auto_narration_timing') {
            formData.append('placeholder_text', languages[languageManager.currentLang].narration_placeholder);
        }

        // 显示加载指示器，禁用表单控件
        showLoading(true);
        fileInput.disabled = true;
        conversionTypeSelect.disabled = true;
        convertButton.disabled = true;
        if (targetLanguageSelect) targetLanguageSelect.disabled = true;

        // 检查是否为SUP转换
        if (isSupConversion) {
            showSupProgress(true);
            taskStateManager.updatePhase('file_upload');
        }

        let monitoringStarted = false;
        try {
            // 发送POST请求到后端API
            const response = await fetch('/api/convert', {
                method: 'POST',
                body: formData
            });

            if (response.ok) {
                const contentType = response.headers.get('content-type');
                
                if (contentType && contentType.includes('application/json') && isSupConversion) {
                    // SUP转换：异步模式
                    const result = await response.json();
                    const taskId = result.task_id;
                    
                    console.log('获取到SUP转换任务ID:', taskId);
                    
                    if (taskId) {
                        console.log('开始监听任务进度:', taskId);
                        taskStateManager.updatePhase('queued');
                        startProgressMonitoring(taskId);
                        monitoringStarted = true;
                    } else {
                        throw new Error('未获取到任务ID');
                    }
                } else {
                    // 其他转换：同步模式
                    taskStateManager.updatePhase('download');
                    
                    // 转换成功，处理文件下载（文件名由后端统一负责命名）
                    const blob = await response.blob();
                    triggerBlobDownload(blob, extractDownloadFilename(response));

                    showMessage(languageManager.getText('conversionComplete'), 'success');
                    taskStateManager.endTask();
                }
            } else {
                const error = await response.json().catch(() => ({}));
                const errorText = response.status === 429 ? languageManager.getText('queueFull')
                    : response.status === 503 ? languageManager.getText('serviceUnavailable')
                    : error.detail || languageManager.getText('conversionFailed');
                showMessage(errorText, response.status === 429 ? 'warning' : 'danger');
                taskStateManager.endTask();
            }
        } catch (error) {
            console.error('请求失败:', error);
            showMessage(`${languageManager.getText('conversionFailed')}: ${error.message}`, 'danger');
            taskStateManager.endTask();
        } finally {
            // 队列满、上传失败或监听初始化失败时也要恢复 SUP 表单。
            if (!monitoringStarted) restoreConverterControls();
        }
    });
}

/**
 * 加载支持的语言列表
 */
async function loadSupportedLanguages() {
    try {
        const response = await fetch('/api/supported-languages');
        const data = await response.json();
        if (data.success) {
            supportedLanguages = data.languages;
            updateLanguageOptions();
        } else {
            console.error('获取语言列表失败:', data.error);
            supportedLanguages = data.languages;
            updateLanguageOptions();
        }
    } catch (error) {
        console.error('加载语言列表失败:', error);
        // 网络失败时仅保留自动模式，不在前端复制可能过时的语言清单。
        supportedLanguages = {
            'zh-CN': { 'auto': languages['zh-CN'].autoDetect },
            'en': { 'auto': languages['en'].autoDetect }
        };
        updateLanguageOptions();
    }
}

/**
 * 更新语言选择框的选项
 */
function updateLanguageOptions() {
    if (!languageManager || !targetLanguageSelect) return;
    
    const currentLang = languageManager.currentLang;
    const langs = supportedLanguages[currentLang] || supportedLanguages['zh-CN'] || {};
    
    const currentValue = targetLanguageSelect.value;
    targetLanguageSelect.innerHTML = '';
    
    Object.entries(langs).forEach(([code, name]) => {
        const option = document.createElement('option');
        option.value = code;
        option.textContent = name;
        if (code === currentValue || (code === 'auto' && !currentValue)) {
            option.selected = true;
        }
        targetLanguageSelect.appendChild(option);
    });
}

/**
 * 更新转换类型下方的动态上下文提示
 * 根据当前生效的转换类型，显示对应的一句话说明（key 为 hint_<转换类型value>）
 */
function updateConversionHint() {
    const hintEl = document.getElementById('conversionHint');
    if (!hintEl || !conversionTypeSelect || !languageManager) return;

    const value = getEffectiveConversionType();

    // 转换类型下拉框仅在格式转换 tab 有意义
    if (conversionTypeContainer) {
        conversionTypeContainer.style.display = currentTab === 'convert' ? 'block' : 'none';
    }
    // SUP 语言选择仅在格式转换 tab 选中 SUP 文件时出现
    if (languageSelectionContainer) {
        const needsOcr = currentTab === 'convert' && fileExtension === '.sup';
        languageSelectionContainer.style.display = needsOcr ? 'block' : 'none';
    }
    // 对白字幕上传区仅在检查 tab 出现
    if (dialogueFileContainer) {
        dialogueFileContainer.style.display = currentTab === 'check' ? 'block' : 'none';
    }

    if (!value) {
        hintEl.style.display = 'none';
        hintEl.textContent = '';
        return;
    }

    const key = 'hint_' + value;
    const text = languageManager.getText(key);
    // getText 在缺失时会原样返回 key，用于判断是否存在对应文案
    if (text && text !== key) {
        hintEl.textContent = text;
        hintEl.style.display = 'block';
    } else {
        hintEl.style.display = 'none';
        hintEl.textContent = '';
    }
}

/**
 * 定义格式转换 tab 的转换类型选项（打轴与检查由各自 tab 固定，不在此列出）
 */
function getConversionOptions() {
    return {
        '.ass': [
            { value: 'ass_to_srt', getText: () => languageManager.getText('assToSrt') },
            { value: 'subtitle_to_excel', getText: () => languageManager.getText('subtitleToExcel') }
        ],
        '.srt': [
            { value: 'subtitle_to_excel', getText: () => languageManager.getText('srtToExcel') }
        ],
        '.xlsx': [
            { value: 'xlsx_to_srt', getText: () => languageManager.getText('xlsxToSrt') }
        ],
        '.sup': [
            { value: 'sup_to_srt', getText: () => languageManager.getText('supToSrt') },
            { value: 'sup_to_excel', getText: () => languageManager.getText('supToExcel') }
        ]
    };
}

// ==================== 功能 tab ====================

/**
 * 初始化功能 tab：绑定点击与键盘事件，并恢复上次选择的 tab
 */
function initTabs() {
    if (!tabButtons.length) return;

    tabButtons.forEach((button, index) => {
        button.addEventListener('click', () => switchTab(button.dataset.tab));
        button.addEventListener('keydown', (event) => {
            if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
            event.preventDefault();
            const offset = event.key === 'ArrowRight' ? 1 : -1;
            const next = tabButtons[(index + offset + tabButtons.length) % tabButtons.length];
            next.focus();
            switchTab(next.dataset.tab);
        });
    });

    let stored = null;
    try {
        stored = localStorage.getItem(TAB_STORAGE_KEY);
    } catch (e) {
        stored = null;
    }
    switchTab(TAB_BUTTON_IDS[stored] ? stored : 'convert', { silent: true });
}

/**
 * 切换功能 tab：更新导航状态、重置表单，并按 tab 应用文案与可接受的文件类型
 */
function switchTab(tab, options = {}) {
    if (!TAB_BUTTON_IDS[tab]) return;
    currentTab = tab;

    tabButtons.forEach(button => {
        const active = button.dataset.tab === tab;
        button.classList.toggle('active', active);
        button.setAttribute('aria-selected', active ? 'true' : 'false');
        button.setAttribute('tabindex', active ? '0' : '-1');
    });
    if (form) form.setAttribute('aria-labelledby', TAB_BUTTON_IDS[tab]);

    // 切换功能时重置文件、结果与提示，避免跨功能残留
    resetConverterState();
    if (checkReportViewer) checkReportViewer.hide();
    hideMessage();

    if (fileInput) fileInput.setAttribute('accept', TAB_ACCEPT[tab]);
    applyTabTexts();
    updateConversionHint();

    if (!options.silent) {
        try {
            localStorage.setItem(TAB_STORAGE_KEY, tab);
        } catch (e) {
            // 隐私模式下可能无法写入，忽略即可
        }
    }
}

/**
 * 按当前 tab 应用上传区文案（语言切换后需重新调用）
 */
function applyTabTexts() {
    if (!languageManager) return;
    const labelKey = TAB_LABEL_KEYS[currentTab];
    const helpKey = TAB_HELP_KEYS[currentTab];
    if (fileLabelEl && labelKey) fileLabelEl.textContent = languageManager.getText(labelKey);
    if (fileHelpEl && helpKey) fileHelpEl.textContent = languageManager.getText(helpKey);
}

/**
 * 重置表单状态：清空文件选择、转换类型与各类提示
 */
function resetConverterState() {
    if (fileInput) fileInput.value = '';
    if (dialogueFileInput) dialogueFileInput.value = '';
    fileExtension = '';

    if (conversionTypeSelect) {
        conversionTypeSelect.innerHTML = `<option value="" selected>${languageManager.getText('selectFile')}</option>`;
        conversionTypeSelect.disabled = true;
    }
    if (convertButton) convertButton.disabled = true;
    if (targetLanguageSelect) targetLanguageSelect.disabled = false;
    showSupProgress(false);
    const cancelButton = document.getElementById('cancelConversionBtn');
    if (cancelButton) cancelButton.hidden = true;
}

/**
 * 当前 tab 下实际生效的转换类型
 */
function getEffectiveConversionType() {
    if (TAB_FIXED_CONVERSION[currentTab]) return TAB_FIXED_CONVERSION[currentTab];
    return conversionTypeSelect ? conversionTypeSelect.value : '';
}

/**
 * 当前 tab 是否接受该扩展名
 */
function isExtensionAllowed(extension) {
    const allowed = TAB_ALLOWED_EXTENSIONS[currentTab] || [];
    return allowed.includes(extension);
}

/**
 * 按文件扩展名重建转换类型下拉框（仅格式转换 tab）
 */
function populateConversionOptions() {
    if (!conversionTypeSelect) return;
    conversionTypeSelect.innerHTML = `<option value="" selected>${languageManager.getText('selectFile')}</option>`;
    const options = getConversionOptions()[fileExtension];
    if (options && options.length > 0) {
        options.forEach(option => {
            const opt = document.createElement('option');
            opt.value = option.value;
            opt.textContent = option.getText();
            conversionTypeSelect.appendChild(opt);
        });
        conversionTypeSelect.disabled = false;
    } else {
        conversionTypeSelect.disabled = true;
    }
}

/**
 * 显示消息的辅助函数
 */
function showMessage(message, type = 'info') {
    messageArea.textContent = message;
    messageArea.className = `alert alert-${type}`;
    messageArea.style.display = 'block';
    
    if (type === 'success' || type === 'danger') {
        messageArea.setAttribute('aria-live', 'assertive');
        setTimeout(() => {
            messageArea.removeAttribute('aria-live');
        }, 2000);
    }
    
    if (type === 'success') {
        setTimeout(() => {
            hideMessage();
        }, 10000);
    }
}

/**
 * 隐藏消息的辅助函数
 */
function hideMessage() {
    messageArea.style.display = 'none';
}

/**
 * 控制加载指示器显示
 */
function showLoading(isLoading) {
    if (isLoading) {
        loadingIndicator.style.display = 'block';
    } else {
        loadingIndicator.style.display = 'none';
    }
}

// ==================== 调试工具函数 ====================

// 为开发者提供的全局调试接口
window.ScriptGridDebug = {
    getTaskStatus: () => {
        if (taskStateManager) {
            return taskStateManager.getStatusInfo();
        }
        return { error: 'TaskStateManager 未初始化' };
    },
    
    startTestTask: (type = 'test') => {
        if (taskStateManager) {
            taskStateManager.startTask(type);
            console.log('测试任务已启动:', type);
            return true;
        }
        return false;
    },
    
    endTestTask: () => {
        if (taskStateManager) {
            taskStateManager.endTask();
            console.log('测试任务已结束');
            return true;
        }
        return false;
    },
    
    testConfirm: () => {
        if (pageCloseHandler) {
            return pageCloseHandler.testConfirm();
        }
        return false;
    },
    
    getConfirmMessage: () => {
        if (taskStateManager) {
            return taskStateManager.getConfirmMessage();
        }
        return null;
    }
};

// ==================== 口述稿智能检查 ====================

/**
 * 从 Content-Disposition 响应头解析文件名（后端统一负责命名）
 */
function extractDownloadFilename(response) {
    const cd = response.headers.get('content-disposition');
    if (!cd) return null;
    // 优先匹配 filename*=utf-8'' 编码格式
    const utf8Match = cd.match(/filename\*=(?:utf-8|UTF-8)''([^;]+)/);
    if (utf8Match) return decodeURIComponent(utf8Match[1].trim());
    // 回退匹配 filename="xxx" 引号格式
    const quotedMatch = cd.match(/filename="([^;]+)"/);
    if (quotedMatch) return quotedMatch[1].trim();
    return null;
}

/**
 * 触发浏览器下载一个 Blob
 */
function triggerBlobDownload(blob, filename) {
    const downloadUrl = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.URL.revokeObjectURL(downloadUrl);
}

/**
 * 组装口述稿检查的表单数据，报告语言跟随前端当前语言
 */
function buildCheckFormData(file) {
    const formData = new FormData();
    formData.append('file', file);
    const dialogueFile = dialogueFileInput && dialogueFileInput.files[0];
    if (dialogueFile) formData.append('dialogue_file', dialogueFile);
    formData.append('lang', languageManager.currentLang);
    return formData;
}

/**
 * 检查过程中禁用或恢复表单控件
 */
function setCheckControlsDisabled(disabled) {
    if (fileInput) fileInput.disabled = disabled;
    if (dialogueFileInput) dialogueFileInput.disabled = disabled;
    if (conversionTypeSelect) conversionTypeSelect.disabled = disabled;
    if (convertButton) convertButton.disabled = disabled;
}

/**
 * 提交口述稿检查并展示报告
 */
async function submitNarrationCheck(file, options = {}) {
    const silent = options.silent === true;
    if (!silent) {
        showLoading(true);
        setCheckControlsDisabled(true);
    }
    try {
        const response = await fetch('/api/check', {
            method: 'POST',
            body: buildCheckFormData(file)
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            showMessage(error.detail || languageManager.getText('checkFailed'), 'danger');
            return;
        }

        const report = await response.json();
        if (checkReportViewer) {
            checkReportViewer.show(report);
        } else {
            showMessage(languageManager.getText('checkReportUnavailable'), 'warning');
        }
        if (!silent) showMessage(languageManager.getText('checkComplete'), 'success');
    } catch (error) {
        console.error('口述稿检查失败:', error);
        showMessage(`${languageManager.getText('checkFailed')}: ${error.message}`, 'danger');
    } finally {
        if (!silent) {
            showLoading(false);
            setCheckControlsDisabled(false);
        }
    }
}

/**
 * 语言切换后按新语言重新生成报告
 */
function refreshCheckReport() {
    const file = fileInput && fileInput.files[0];
    if (!file) return;
    submitNarrationCheck(file, { silent: true });
}

/**
 * 下载 xlsx 格式的检查报告
 */
async function downloadCheckReport() {
    const file = fileInput && fileInput.files[0];
    if (!file) {
        showMessage(languageManager.getText('selectFileWarning'), 'warning');
        return;
    }
    if (checkReportViewer) checkReportViewer.setDownloading(true);
    try {
        const response = await fetch('/api/check/export', {
            method: 'POST',
            body: buildCheckFormData(file)
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            showMessage(error.detail || languageManager.getText('checkExportFailed'), 'danger');
            return;
        }

        const blob = await response.blob();
        triggerBlobDownload(blob, extractDownloadFilename(response));
        showMessage(languageManager.getText('checkExportComplete'), 'success');
    } catch (error) {
        console.error('检查报告下载失败:', error);
        showMessage(`${languageManager.getText('checkExportFailed')}: ${error.message}`, 'danger');
    } finally {
        if (checkReportViewer) checkReportViewer.setDownloading(false);
    }
}

// 页面加载时初始化
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});
