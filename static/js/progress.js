/** SUP 排队、进度、协作取消和下载。关闭连接不会取消服务器任务。 */
let currentSupTask = null;

function showSupProgress(show) {
    const element = document.getElementById('supProgress');
    if (element) element.style.display = show ? 'block' : 'none';
}

function restoreConverterControls() {
    const button = document.getElementById('cancelConversionBtn');
    const restoreFocus = button && document.activeElement === button;
    showLoading(false);
    showSupProgress(false);
    if (fileInput) fileInput.disabled = false;
    if (conversionTypeSelect) conversionTypeSelect.disabled = false;
    if (convertButton) convertButton.disabled = false;
    if (targetLanguageSelect) targetLanguageSelect.disabled = false;
    if (button) {
        button.hidden = true;
        button.disabled = false;
    }
    if (restoreFocus && convertButton) convertButton.focus();
}

function updateSupProgress(current, total, message, percentage, data = {}) {
    const bar = document.getElementById('progressBar');
    const title = document.getElementById('phaseTitle');
    const detail = document.getElementById('progressMessage');
    const frame = document.getElementById('frameProgress');
    const subtitles = document.getElementById('subtitleCount');
    const percent = Math.max(0, Math.min(100, Number(percentage) || 0));
    const phases = languages[languageManager.currentLang].phases;
    const phaseText = phases[data.phase] || message;
    if (bar) {
        bar.style.width = percent + '%';
        bar.setAttribute('aria-valuenow', percent);
        bar.textContent = percent + '%';
    }
    if (title) title.textContent = phaseText;
    if (frame) frame.textContent = `${data.current_frame ?? current ?? 0} / ${data.total_frames ?? total ?? 0}`;
    if (subtitles) {
        subtitles.textContent = languageManager.getText('subtitleCountValue').replace('{count}', data.subtitle_count || 0);
    }
    if (detail) {
        if (data.status === 'queued') {
            detail.textContent = languageManager.getText('queuePosition').replace('{position}', data.queue_position || 1);
        } else if (data.phase === 'ocr_processing' || data.phase === 'timeline_parsing') {
            detail.textContent = languageManager.getText('supProgress')
                .replace('{current}', data.current_frame ?? current ?? 0)
                .replace('{total}', data.total_frames ?? total ?? 0);
        } else {
            detail.textContent = phaseText;
        }
    }
}

function refreshSupProgressLanguage() {
    const data = currentSupTask && currentSupTask.lastPayload;
    if (data && languageManager) {
        updateSupProgress(data.current, data.total, data.message || '', data.percentage, data);
    }
}

function closeProgressConnection() {
    if (currentSupTask && currentSupTask.source) currentSupTask.source.close();
}

function finishSupTask(task, message, type = 'info') {
    if (currentSupTask !== task) return;
    closeProgressConnection();
    currentSupTask = null;
    if (taskStateManager) taskStateManager.endTask();
    restoreConverterControls();
    if (message) showMessage(message, type);
}

async function downloadSupResult(task, data) {
    if (currentSupTask !== task || task.downloading) return;
    task.downloading = true;
    closeProgressConnection();
    const button = document.getElementById('cancelConversionBtn');
    if (button) button.disabled = true;
    if (taskStateManager) taskStateManager.updatePhase('download');
    try {
        const response = await fetch(`/api/download/${encodeURIComponent(task.id)}`);
        if (!response.ok) throw new Error(languageManager.getText(response.status === 404 ? 'taskExpired' : 'downloadFailed'));
        const blob = await response.blob();
        if (currentSupTask !== task) return;
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = data.output_filename || 'output';
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(url);
        const warningCount = data.warning_count || 0;
        const message = warningCount
            ? languageManager.getText('partialOcrWarning').replace('{count}', warningCount)
            : languageManager.getText('conversionComplete');
        finishSupTask(task, message, warningCount ? 'warning' : 'success');
    } catch (error) {
        finishSupTask(task, `${languageManager.getText('downloadFailed')}: ${error.message}`, 'danger');
    }
}

function handleSupStatus(task, data) {
    if (currentSupTask !== task || task.downloading) return;
    if (task.cancelling && (data.status === 'queued' || data.status === 'processing')) return;
    task.lastPayload = data;
    if (taskStateManager && data.phase) taskStateManager.updatePhase(data.phase);
    updateSupProgress(data.current, data.total, data.message || '', data.percentage, data);
    if (data.status === 'complete') {
        downloadSupResult(task, data);
    } else if (data.status === 'cancelled') {
        finishSupTask(task, languageManager.getText('taskCancelled'));
    } else if (data.status === 'error') {
        const message = data.code === 'task_expired' ? languageManager.getText('taskExpired') : data.message;
        finishSupTask(task, `${languageManager.getText('conversionFailed')}: ${message}`, 'danger');
    } else if (data.status === 'cancelling') {
        const button = document.getElementById('cancelConversionBtn');
        if (button) button.disabled = true;
    }
}

function startProgressMonitoring(taskId) {
    closeProgressConnection();
    const task = { id: taskId, source: null, downloading: false, cancelling: false };
    currentSupTask = task;
    if (taskStateManager) taskStateManager.taskId = taskId;
    const button = document.getElementById('cancelConversionBtn');
    if (button) {
        button.hidden = false;
        button.disabled = false;
    }
    updateSupProgress(0, 0, '', 0, { status: 'queued', phase: 'queued' });
    task.source = new EventSource(`/api/progress/${encodeURIComponent(taskId)}`);
    task.source.onmessage = (event) => {
        try {
            handleSupStatus(task, JSON.parse(event.data));
        } catch (error) {
            finishSupTask(task, languageManager.getText('progressDisconnected'), 'warning');
            console.warn('进度消息解析失败：', error);
        }
    };
    task.source.onerror = () => {
        if (currentSupTask !== task || task.downloading) return;
        if (task.source.readyState === EventSource.CLOSED) {
            finishSupTask(task, languageManager.getText('progressDisconnected'), 'warning');
        } else {
            // EventSource 自行重连；保留取消入口，不把网络故障当作任务完成。
            showMessage(languageManager.getText('progressReconnecting'), 'warning');
        }
    };
    task.source.onopen = () => {
        if (currentSupTask === task) hideMessage();
    };
}

async function cancelCurrentConversion() {
    const task = currentSupTask;
    if (!task || task.cancelling || task.downloading) return;
    task.cancelling = true;
    const button = document.getElementById('cancelConversionBtn');
    if (button) button.disabled = true;
    try {
        const response = await fetch(`/api/cancel/${encodeURIComponent(task.id)}`, { method: 'POST' });
        if (!response.ok) throw new Error(languageManager.getText(response.status === 404 ? 'taskExpired' : 'cancelFailed'));
        handleSupStatus(task, await response.json());
    } catch (error) {
        if (currentSupTask !== task || task.downloading) return;
        task.cancelling = false;
        if (button) button.disabled = false;
        showMessage(`${languageManager.getText('cancelFailed')}: ${error.message}`, 'warning');
    }
}
