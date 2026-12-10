/**
 * 述格 (ScriptGrid) - 口述稿检查报告模块
 * 负责检查报告的渲染、语言切换刷新与报告下载入口
 * 结构对称于 UsageGuideViewer，复用现有模态框与国际化基础设施
 */

class CheckReportViewer {
    constructor(languageManager) {
        this.languageManager = languageManager;
        this.report = null;
        this.modalInstance = null;
        this.modalEl = null;
        this.modalBody = null;
        this.downloadBtn = null;
        // 由 app.js 注入：点击下载、报告语言需要刷新时的回调
        this.onDownload = null;
        this.onRefreshRequest = null;
    }

    /**
     * 初始化模块
     */
    init() {
        this.modalEl = document.getElementById('checkReportModal');
        this.modalBody = document.getElementById('checkReportModalBody');
        this.downloadBtn = document.getElementById('downloadReportBtn');

        // 初始化 Bootstrap Modal 实例（防御 Bootstrap 未加载的情况）
        if (this.modalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            this.modalInstance = new bootstrap.Modal(this.modalEl);
        }

        if (this.downloadBtn) {
            this.downloadBtn.addEventListener('click', () => {
                if (typeof this.onDownload === 'function') this.onDownload();
            });
        }
    }

    /**
     * 展示一份新的检查报告
     */
    show(report) {
        this.report = report;
        this.render();
        if (this.modalInstance) this.modalInstance.show();
    }

    /**
     * 关闭报告模态框（切换功能 tab 时调用）
     */
    hide() {
        this.report = null;
        // 关闭前移走模态框内的焦点，避免 aria-hidden 作用于仍持有焦点的元素
        if (this.modalEl && document.activeElement && this.modalEl.contains(document.activeElement)) {
            document.activeElement.blur();
        }
        if (this.modalInstance) this.modalInstance.hide();
    }

    /**
     * 模态框当前是否处于打开状态
     */
    isOpen() {
        return !!(this.modalEl && this.modalEl.classList.contains('show'));
    }

    /**
     * 渲染报告内容
     */
    render() {
        if (!this.modalBody || !this.languageManager || !this.report) return;

        const getText = (key) => this.languageManager.getText(key);
        const report = this.report;
        const counts = report.counts || {};
        const labels = report.severity_labels || {};
        // 分隔符跟随界面语言，避免英文界面下出现中文标点
        const colon = this.languageManager.currentLang === 'en' ? ': ' : '：';
        const semicolon = this.languageManager.currentLang === 'en' ? '; ' : '；';

        let html = '<div class="check-report-summary">';
        html += `<span class="badge bg-secondary">${this.escapeHtml(getText('checkSummaryTotal'))}${colon}${this.escapeHtml(report.total_entries)}</span>`;
        html += `<span class="badge bg-danger">${this.escapeHtml(labels.error || getText('checkSummaryError'))}${colon}${this.escapeHtml(counts.error || 0)}</span>`;
        html += `<span class="badge bg-warning text-dark">${this.escapeHtml(labels.warning || getText('checkSummaryWarning'))}${colon}${this.escapeHtml(counts.warning || 0)}</span>`;
        html += `<span class="badge bg-info text-dark">${this.escapeHtml(labels.info || getText('checkSummaryInfo'))}${colon}${this.escapeHtml(counts.info || 0)}</span>`;
        html += '</div>';

        if (report.skipped_rules && report.skipped_rules.length > 0) {
            const names = report.skipped_rules.map(item => `${item.rule_id} ${item.name}`).join(semicolon);
            html += `<div class="alert alert-secondary py-2 check-report-note">${this.escapeHtml(getText('checkSummarySkipped'))}${colon}${this.escapeHtml(names)}</div>`;
        }
        if (report.dialogue_ignored) {
            const text = getText('checkSummaryDialogueIgnored').replace('{count}', report.dialogue_ignored);
            html += `<div class="alert alert-warning py-2 check-report-note">${this.escapeHtml(text)}</div>`;
        }

        const issues = report.issues || [];
        if (issues.length === 0) {
            html += `<p class="text-center text-muted my-4">${this.escapeHtml(getText('checkNoIssue'))}</p>`;
        } else {
            const columns = [
                'checkTablePosition', 'checkTableIndex', 'checkTableTime', 'checkTableSeverity',
                'checkTableRule', 'checkTableMessage', 'checkTableSuggestion',
            ];
            html += '<div class="table-responsive"><table class="table table-sm check-report-table">';
            html += '<thead><tr>';
            columns.forEach(key => {
                html += `<th scope="col">${this.escapeHtml(getText(key))}</th>`;
            });
            html += '</tr></thead><tbody>';
            issues.forEach(issue => {
                const badgeClass = issue.severity === 'error' ? 'bg-danger'
                    : issue.severity === 'warning' ? 'bg-warning text-dark' : 'bg-info text-dark';
                html += '<tr>';
                html += `<th scope="row">${this.escapeHtml(issue.position)}</th>`;
                html += `<td>${this.escapeHtml(issue.entry_index)}</td>`;
                html += `<td class="text-nowrap">${this.escapeHtml(issue.start)}<br>${this.escapeHtml(issue.end)}</td>`;
                html += `<td><span class="badge ${badgeClass}">${this.escapeHtml(issue.severity_label)}</span></td>`;
                html += `<td>${this.escapeHtml(issue.rule_id)}</td>`;
                html += `<td>${this.escapeHtml(issue.message)}</td>`;
                html += `<td>${this.escapeHtml(issue.suggestion)}</td>`;
                html += '</tr>';
            });
            html += '</tbody></table></div>';
        }

        this.modalBody.innerHTML = html;
    }

    /**
     * 报告下载过程中的按钮状态
     */
    setDownloading(isDownloading) {
        if (this.downloadBtn) this.downloadBtn.disabled = isDownloading;
    }

    /**
     * 语言切换时刷新报告：报告文案由后端按语言渲染，需要重新请求
     */
    onLanguageChange() {
        if (!this.isOpen() || !this.report) return;
        if (typeof this.onRefreshRequest === 'function') {
            this.onRefreshRequest();
        } else {
            this.render();
        }
    }

    /**
     * HTML 转义，防止 XSS
     */
    escapeHtml(value) {
        const div = document.createElement('div');
        div.textContent = value === null || value === undefined ? '' : String(value);
        return div.innerHTML;
    }
}
