/**
 * 述格 (ScriptGrid) - 更新日志模块
 * 负责更新日志的懒加载、渲染、语言切换和"NEW"提醒
 */

class ChangelogViewer {
    constructor(languageManager) {
        this.languageManager = languageManager;
        this.changelogData = null;
        this.dataLoaded = false;
        this._loading = false;
        this.modalInstance = null;
        this.versionBadge = null;
        this.modalBody = null;
        this.storageKey = 'scriptgrid-changelog-viewed-version';
        // 自动弹窗在本次会话只触发一次
        this._autoShown = false;
    }

    /**
     * 初始化模块
     */
    init() {
        this.versionBadge = document.getElementById('versionBadge');
        this.modalBody = document.getElementById('changelogModalBody');

        // 初始化 Bootstrap Modal 实例（防御 Bootstrap 未加载的情况）
        const modalEl = document.getElementById('changelogModal');
        if (modalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            this.modalInstance = new bootstrap.Modal(modalEl);

            // 模态框打开后标记为已查看
            modalEl.addEventListener('shown.bs.modal', () => {
                try { this.markAsViewed(); } catch (e) { /* 静默 */ }
                this.hideNewBadge();
            });
        }

        // 绑定版本徽章点击事件
        if (this.versionBadge) {
            this.versionBadge.addEventListener('click', (e) => {
                e.preventDefault();
                this.openModal();
            });
        }

        // 尽早获取真实版本号，避免底部显示 HTML 中硬编码的旧版本
        this.loadData().then(() => {
            const hasUnread = this._checkNewBadge(this.changelogData?.current_version);
            // 有未读版本（含首次访问）时自动弹出更新日志
            if (hasUnread) {
                this.autoOpenModal();
            }
        });
    }

    /**
     * 根据版本号检查是否显示 NEW 标记
     */
    _checkNewBadge(version) {
        if (!version) return false;
        const viewedVersion = this._safeGetStorage(this.storageKey);
        const hasUnread = !viewedVersion || this.compareVersions(version, viewedVersion) > 0;
        if (hasUnread) {
            this.showNewBadge();
        }
        return hasUnread;
    }

    /**
     * 懒加载更新日志数据
     */
    async loadData() {
        if (this.dataLoaded || this._loading) return;
        this._loading = true;

        try {
            const response = await fetch('/static/data/changelog.json');
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            this.changelogData = await response.json();
            this.dataLoaded = true;
            // 加载成功后同步更新版本徽章文字
            if (this.versionBadge && this.changelogData.current_version) {
                this.versionBadge.textContent = `v${this.changelogData.current_version}`;
                this.versionBadge.dataset.version = this.changelogData.current_version;
            }
        } catch (error) {
            console.error('加载更新日志失败:', error);
            this.changelogData = null;
        } finally {
            this._loading = false;
        }
    }

    /**
     * 打开模态框
     */
    async openModal() {
        if (!this.modalInstance) return;

        // 显示加载状态
        this.showLoading();

        // 打开模态框
        this.modalInstance.show();

        // 懒加载数据
        if (!this.dataLoaded) {
            await this.loadData();
        }

        // 渲染内容
        this.render();
    }

    /**
     * 有未读版本时自动打开模态框
     * 仅在页面加载阶段触发一次；模态框已被手动打开时不重复触发
     */
    autoOpenModal() {
        if (this._autoShown || !this.modalInstance) return;

        const modalEl = document.getElementById('changelogModal');
        if (modalEl && modalEl.classList.contains('show')) return;

        this._autoShown = true;
        this.openModal();
    }

    /**
     * 渲染更新日志内容
     * 最新版平铺展示，历史版本收进手风琴并默认收起
     */
    render() {
        if (!this.modalBody || !this.languageManager) return;

        // 数据加载失败
        if (!this.changelogData) {
            this.showError();
            return;
        }

        const releases = this.changelogData.releases || [];
        if (releases.length === 0) {
            this.modalBody.innerHTML = `<p class="text-center text-muted">${this.escapeHtml(this.languageManager.getText('changelogEmpty'))}</p>`;
            return;
        }

        // 记录当前展开的历史版本，重渲染（语言切换）后恢复
        const expandedVersion = this.getExpandedVersion();

        // 最新版平铺展示
        let html = this.renderRelease(releases[0], true);

        // 历史版本收进手风琴，默认全部收起
        const history = releases.slice(1);
        if (history.length > 0) {
            html += '<div class="accordion changelog-accordion" id="changelogAccordion">';
            history.forEach((release, index) => {
                const version = String(release.version || '');
                const expanded = expandedVersion === version;
                const collapseId = `changelogCollapse${index}`;
                const headingId = `changelogHeading${index}`;

                html += '<div class="accordion-item">';
                html += `   <h2 class="accordion-header" id="${headingId}">`;
                html += `       <button class="accordion-button${expanded ? '' : ' collapsed'}" type="button" data-bs-toggle="collapse" data-bs-target="#${collapseId}" aria-expanded="${expanded}" aria-controls="${collapseId}" data-version="${this.escapeHtml(version)}">`;
                html += `           <span class="changelog-version">v${this.escapeHtml(version)}</span>`;
                html += `           <span class="changelog-date">${this.escapeHtml(String(release.date || ''))}</span>`;
                html += '       </button>';
                html += '   </h2>';
                html += `   <div id="${collapseId}" class="accordion-collapse collapse${expanded ? ' show' : ''}" aria-labelledby="${headingId}" data-bs-parent="#changelogAccordion">`;
                html += '       <div class="accordion-body">';
                html += this.renderReleaseBody(release);
                html += '       </div>';
                html += '   </div>';
                html += '</div>';
            });
            html += '</div>';
        }

        this.modalBody.innerHTML = html;
    }

    /**
     * 渲染单个版本的完整区块（平铺样式）
     * @param {Object} release 版本条目
     * @param {boolean} isLatest 是否为最新版本
     */
    renderRelease(release, isLatest) {
        let html = '<div class="changelog-release">';
        html += '   <div class="changelog-release-header">';
        html += `       <span class="changelog-version">v${this.escapeHtml(String(release.version || ''))}</span>`;
        html += `       <span class="changelog-date">${this.escapeHtml(String(release.date || ''))}</span>`;
        if (isLatest) {
            html += `       <span class="badge bg-success changelog-latest-badge">${this.escapeHtml(this.languageManager.getText('changelogLatest'))}</span>`;
        }
        html += '   </div>';
        html += '   <div class="changelog-release-body">';
        html += this.renderReleaseBody(release);
        html += '   </div>';
        html += '</div>';
        return html;
    }

    /**
     * 渲染版本内的变更分类（新增 / 优化 / 修复）
     * @param {Object} release 版本条目
     */
    renderReleaseBody(release) {
        const lang = this.languageManager.currentLang;
        const changes = (release.changes && (release.changes[lang] || release.changes['zh-CN'])) || {};

        let html = '';
        // 新增
        if (changes.new && changes.new.length > 0) {
            html += this.renderSection('new', changes.new);
        }
        // 优化
        if (changes.improved && changes.improved.length > 0) {
            html += this.renderSection('improved', changes.improved);
        }
        // 修复
        if (changes.fixed && changes.fixed.length > 0) {
            html += this.renderSection('fixed', changes.fixed);
        }
        return html;
    }

    /**
     * 读取当前展开的历史版本号（用于语言切换后恢复展开状态）
     */
    getExpandedVersion() {
        if (!this.modalBody) return null;
        const expanded = this.modalBody.querySelector('#changelogAccordion .accordion-collapse.show');
        if (!expanded) return null;
        const button = this.modalBody.querySelector(`[aria-controls="${expanded.id}"]`);
        return button ? button.dataset.version : null;
    }

    /**
     * 渲染单个分类区块
     */
    renderSection(type, items) {
        const labels = {
            new: this.languageManager.getText('changelogNew'),
            improved: this.languageManager.getText('changelogImproved'),
            fixed: this.languageManager.getText('changelogFixed')
        };

        // 使用内联 SVG 图标（含 aria-hidden 避免屏幕阅读器朗读路径数据）
        const svgs = {
            new: '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-plus-circle-fill text-success" viewBox="0 0 16 16"><path d="M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0zM8.5 4.5a.5.5 0 0 0-1 0v3h-3a.5.5 0 0 0 0 1h3v3a.5.5 0 0 0 1 0v-3h3a.5.5 0 0 0 0-1h-3v-3z"/></svg>',
            improved: '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-lightning-charge-fill text-warning" viewBox="0 0 16 16"><path d="M11.251.068a.5.5 0 0 1 .227.58L9.677 6.5H13a.5.5 0 0 1 .364.843l-8 8.5a.5.5 0 0 1-.842-.49L6.323 9.5H3a.5.5 0 0 1-.364-.843l8-8.5a.5.5 0 0 1 .615-.09z"/></svg>',
            fixed: '<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-bug-fill text-danger" viewBox="0 0 16 16"><path d="M4.978.855a.5.5 0 1 0-.956.29l.41 1.352A4.985 4.985 0 0 0 3 3.3c-.6 0-1.164.166-1.657.459L.706 1.293a.5.5 0 1 0-.707.707l.71.71A2.99 2.99 0 0 0 0 6.5v1A1.5 1.5 0 0 0 1.5 9H2v2.5a.5.5 0 0 0 .146.354l.854.853V13.5a.5.5 0 0 0 1 0V12h6v1.5a.5.5 0 0 0 1 0v-1.293l.854-.853A.5.5 0 0 0 12 11.5V9h.5A1.5 1.5 0 0 0 14 7.5v-1a2.99 2.99 0 0 0-.709-1.96l.71-.71a.5.5 0 1 0-.707-.707l-.71.71A3.49 3.49 0 0 0 11 3.3c-.337 0-.66.066-.962.187l.41-1.352a.5.5 0 1 0-.956-.29l-.472 1.557A3.73 3.73 0 0 0 8 3.5c-.555 0-1.078.121-1.55.337L5.978.855z"/></svg>'
        };

        let html = '<div class="changelog-section">';
        html += `    <h6 class="changelog-section-title">${svgs[type]} <span>${labels[type]}</span></h6>`;
        html += '    <ul class="changelog-item-list">';
        items.forEach(item => {
            html += `    <li>${this.escapeHtml(item)}</li>`;
        });
        html += '    </ul>';
        html += '</div>';

        return html;
    }

    /**
     * 显示加载中状态
     */
    showLoading() {
        if (this.modalBody) {
            this.modalBody.innerHTML = `
                <div class="text-center py-4">
                    <div class="spinner-border spinner-border-sm text-primary" role="status">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    <p class="mt-2 text-muted">${this.languageManager.getText('changelogLoading')}</p>
                </div>
            `;
        }
    }

    /**
     * 显示错误状态
     */
    showError() {
        if (this.modalBody) {
            this.modalBody.innerHTML = `
                <div class="text-center py-4">
                    <p class="text-danger">${this.languageManager.getText('changelogError')}</p>
                </div>
            `;
        }
    }

    /**
     * 显示 NEW 标记
     */
    showNewBadge() {
        if (this.versionBadge) {
            this.versionBadge.classList.add('has-update');
        }
    }

    /**
     * 隐藏 NEW 标记
     */
    hideNewBadge() {
        if (this.versionBadge) {
            this.versionBadge.classList.remove('has-update');
        }
    }

    /**
     * 标记当前版本为已查看
     */
    markAsViewed() {
        if (this.changelogData && this.changelogData.current_version) {
            this._safeSetStorage(this.storageKey, this.changelogData.current_version);
        }
    }

    /**
     * 比较版本号 (返回: 1=v1>v2, 0=相等, -1=v1<v2)
     */
    compareVersions(v1, v2) {
        if (!v1 || !v2) return 0;
        const parts1 = v1.split('.').map(Number);
        const parts2 = v2.split('.').map(Number);
        const maxLen = Math.max(parts1.length, parts2.length);

        for (let i = 0; i < maxLen; i++) {
            const p1 = parts1[i] || 0;
            const p2 = parts2[i] || 0;
            if (p1 > p2) return 1;
            if (p1 < p2) return -1;
        }
        return 0;
    }

    /**
     * 安全的 localStorage 读取
     */
    _safeGetStorage(key) {
        try { return localStorage.getItem(key); } catch (e) { return null; }
    }

    /**
     * 安全的 localStorage 写入
     */
    _safeSetStorage(key, value) {
        try { localStorage.setItem(key, value); } catch (e) { /* 静默失败 */ }
    }

    /**
     * HTML 转义，防止 XSS
     */
    escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    /**
     * 语言切换时重新渲染（如果模态框已打开）
     */
    onLanguageChange() {
        // 如果模态框正在显示，重新渲染内容
        const modalEl = document.getElementById('changelogModal');
        if (modalEl && modalEl.classList.contains('show')) {
            this.render();
        }
    }
}
