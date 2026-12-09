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
let supportedLanguages = {};

// DOM元素
let fileInput, conversionTypeSelect, convertButton, form, messageArea, loadingIndicator;
let languageSelectionContainer, targetLanguageSelect;
let fileExtension = '';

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
    
    // 绑定事件监听器
    bindEventListeners();
    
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
        if (file) {
            const fileName = file.name;
            fileExtension = fileName.substring(fileName.lastIndexOf('.')).toLowerCase();

            // 重置并更新转换类型下拉框
            conversionTypeSelect.innerHTML = `<option value="" selected>${languageManager.getText('selectFile')}</option>`;
            conversionTypeSelect.disabled = false;

            const options = getConversionOptions()[fileExtension];
            if (options && options.length > 0) {
                options.forEach(option => {
                    const opt = document.createElement('option');
                    opt.value = option.value;
                    opt.textContent = option.getText();
                    conversionTypeSelect.appendChild(opt);
                });
                convertButton.disabled = false;
                hideMessage();
                
                // 检查是否为SUP文件
                if (fileExtension === '.sup') {
                    languageSelectionContainer.style.display = 'block';
                } else {
                    languageSelectionContainer.style.display = 'none';
                }
            } else {
                conversionTypeSelect.disabled = true;
                convertButton.disabled = true;
                languageSelectionContainer.style.display = 'none';
                showMessage(languageManager.getText('unsupportedFile'), 'warning');
            }
        } else {
            // 如果没有选择文件，重置状态
            fileExtension = '';
            conversionTypeSelect.innerHTML = `<option value="" selected>${languageManager.getText('selectFile')}</option>`;
            conversionTypeSelect.disabled = true;
            convertButton.disabled = true;
            languageSelectionContainer.style.display = 'none';
            hideMessage();
        }

        // 文件变更后转换类型被重置，同步更新动态提示
        updateConversionHint();
    });

    // 转换类型变更时更新动态提示
    conversionTypeSelect.addEventListener('change', updateConversionHint);

    // 表单提交事件监听器
    form.addEventListener('submit', async function (e) {
        e.preventDefault();

        const file = fileInput.files[0];
        const conversionType = conversionTypeSelect.value;

        if (!file) {
            showMessage(languageManager.getText('selectFileWarning'), 'warning');
            return;
        }

        if (!conversionType) {
            showMessage(languageManager.getText('selectTypeWarning'), 'warning');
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
                    
                    // 转换成功，处理文件下载
                    const blob = await response.blob();
                    const downloadUrl = window.URL.createObjectURL(blob);
                    const link = document.createElement('a');
                    link.href = downloadUrl;
                    
                    // 从 Content-Disposition 响应头获取文件名（后端统一负责命名）
                    let filename = null;
                    const cd = response.headers.get('content-disposition');
                    if (cd) {
                        // 优先匹配 filename*=utf-8'' 编码格式
                        const utf8Match = cd.match(/filename\*=(?:utf-8|UTF-8)''([^;]+)/);
                        if (utf8Match) {
                            filename = decodeURIComponent(utf8Match[1].trim());
                        } else {
                            // 回退匹配 filename="xxx" 引号格式
                            const quotedMatch = cd.match(/filename="([^;]+)"/);
                            if (quotedMatch) {
                                filename = quotedMatch[1].trim();
                            }
                        }
                    }
                    
                    link.download = filename;
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                    window.URL.revokeObjectURL(downloadUrl);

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
 * 根据当前所选转换类型，显示对应的一句话说明（key 为 hint_<转换类型value>）
 */
function updateConversionHint() {
    const hintEl = document.getElementById('conversionHint');
    if (!hintEl || !conversionTypeSelect || !languageManager) return;

    const value = conversionTypeSelect.value;
    if (languageSelectionContainer) {
        const needsOcr = fileExtension === '.sup' && value !== 'auto_narration_timing';
        languageSelectionContainer.style.display = needsOcr ? 'block' : 'none';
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
 * 定义转换类型选项
 */
function getConversionOptions() {
    return {
        '.ass': [
            { value: 'ass_to_srt', getText: () => languageManager.getText('assToSrt') },
            { value: 'subtitle_to_excel', getText: () => languageManager.getText('subtitleToExcel') },
            { value: 'auto_narration_timing', getText: () => languageManager.getText('auto_narration_timing') }
        ],
        '.srt': [
            { value: 'subtitle_to_excel', getText: () => languageManager.getText('srtToExcel') },
            { value: 'auto_narration_timing', getText: () => languageManager.getText('auto_narration_timing') }
        ],
        '.xlsx': [
            { value: 'xlsx_to_srt', getText: () => languageManager.getText('xlsxToSrt') }
        ],
        '.sup': [
            { value: 'sup_to_srt', getText: () => languageManager.getText('supToSrt') },
            { value: 'sup_to_excel', getText: () => languageManager.getText('supToExcel') },
            { value: 'auto_narration_timing', getText: () => languageManager.getText('auto_narration_timing') }
        ]
    };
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

// 页面加载时初始化
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});
