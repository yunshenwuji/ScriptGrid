async (page) => {
    // 显式浏览器验收脚本：只访问本地服务，所有转换均使用真实 API。
    const base = 'http://127.0.0.1:8765';
    const output = 'C:/ScriptGrid/test/.verification/';
    const created = new Set();
    const errors = [];
    const evidence = { screenshots: [], steps: [] };
    page.on('pageerror', error => errors.push(error.message));
    page.on('dialog', dialog => dialog.accept());
    const assert = (condition, message) => { if (!condition) throw new Error(message); };
    const screenshot = async (target, name) => {
        const path = output + name + '.png';
        await target.screenshot({ path, fullPage: true });
        evidence.screenshots.push(path);
    };
    const state = async (id) => {
        const response = await page.request.get(`${base}/api/progress/${id}`, { timeout: 5000 });
        // 仅用于终态查询；运行中的 SSE 使用页面监听，不等待完整响应。
        const body = await response.text();
        const event = body.split('\n').find(line => line.startsWith('data: '));
        return event ? JSON.parse(event.substring(6)) : { status: response.status() };
    };
    let queuedPage;
    try {
        await page.goto(base);
        await page.setViewportSize({ width: 1200, height: 900 });
        await page.evaluate(() => languageManager.updateLanguage('zh-CN'));
        assert(await page.locator('#convertBtn').isDisabled(), '初始转换按钮应禁用');
        await page.locator('#langSwitchBtn').focus();
        await page.keyboard.press('Enter');
        assert(await page.locator('#convertBtn').textContent() === 'Start Processing', '键盘语言切换失败');
        await page.locator('#langSwitchBtn').click();
        await screenshot(page, 'edge-home');
        evidence.steps.push('中文/英文、键盘切换和初始按钮状态通过');

        await page.locator('#subtitleFile').setInputFiles('C:/ScriptGrid/test/ass/input.ass');
        await page.locator('#conversionType').selectOption('ass_to_srt');
        const downloadPromise = page.waitForEvent('download');
        await page.locator('#convertBtn').click();
        const download = await downloadPromise;
        await download.saveAs(output + 'edge-ass-output.srt');
        assert(download.suggestedFilename() === 'input.srt', '同步下载文件名不正确');
        await page.locator('#messageArea.alert-success').waitFor();
        await screenshot(page, 'edge-ass-success');
        evidence.steps.push('真实 ASS 转换、落盘下载和成功提示通过');

        await page.locator('#subtitleFile').setInputFiles({
            name: 'invalid.sup', mimeType: 'application/octet-stream', buffer: Buffer.from('invalid SUP fixture')
        });
        await page.locator('#conversionType').selectOption('sup_to_srt');
        const invalidResponse = page.waitForResponse(response => response.url().endsWith('/api/convert') && response.request().method() === 'POST');
        await page.locator('#convertBtn').click();
        const invalidId = (await (await invalidResponse).json()).task_id;
        created.add(invalidId);
        await page.locator('#messageArea.alert-danger').waitFor();
        assert(await page.locator('#convertBtn').isEnabled(), '错误后表单未恢复');
        const errorText = await page.locator('#messageArea').textContent();
        assert(!errorText.includes('AppData') && !errorText.includes('scriptgrid-'), '错误泄露内部临时路径');
        await screenshot(page, 'edge-invalid-sup');
        evidence.steps.push('无效 SUP、错误路径脱敏和控件恢复通过');

        await page.locator('#subtitleFile').setInputFiles('C:/ScriptGrid/test/sup/input.sup');
        await page.locator('#conversionType').selectOption('sup_to_srt');
        await page.locator('#targetLanguage').selectOption('ch_sim');
        const runningResponse = page.waitForResponse(response => response.url().endsWith('/api/convert') && response.request().method() === 'POST');
        await page.locator('#convertBtn').click();
        const runningId = (await (await runningResponse).json()).task_id;
        created.add(runningId);
        await page.waitForFunction(() => currentSupTask?.lastPayload?.phase === 'ocr_processing' && currentSupTask.lastPayload.subtitle_count > 0, null, { timeout: 30000 });
        const running = await page.evaluate(() => currentSupTask.lastPayload);
        assert(running.current_frame > 0 && running.subtitle_count > 0, '没有真实 OCR 计数');
        await screenshot(page, 'edge-ocr-running-zh');
        await page.locator('#langSwitchBtn').click();
        assert((await page.locator('#cancelConversionBtn').textContent()).trim() === 'Cancel Task', '取消按钮未翻译');
        assert((await page.locator('#phaseTitle').textContent()).includes('Recognizing'), '阶段标题未翻译');
        await screenshot(page, 'edge-ocr-running-en');
        evidence.steps.push({ real_ocr: running });

        // 某些 Chromium 版本的离线模拟不会切断已建立的 SSE，显式关闭实际客户端连接。
        const beforeDisconnect = await page.evaluate(() => {
            const frame = currentSupTask.lastPayload.current_frame;
            closeProgressConnection();
            return frame;
        });
        await page.waitForTimeout(1200);
        assert(await page.locator('#cancelConversionBtn').isVisible(), '连接关闭后取消入口丢失');
        await page.evaluate(id => startProgressMonitoring(id), runningId);
        await page.waitForFunction(frame => currentSupTask?.lastPayload?.phase === 'ocr_processing'
            && currentSupTask.lastPayload.current_frame > frame, beforeDisconnect, { timeout: 15000 });
        assert(await page.evaluate(() => taskStateManager.isTaskRunning), '重连后任务状态错误');
        evidence.steps.push('主动关闭并重建真实 SSE 后帧数继续增长，后台未被取消');

        const queued = await page.evaluate(async () => {
            const file = document.getElementById('subtitleFile').files[0];
            const data = new FormData();
            data.append('file', file);
            data.append('conversion_type', 'sup_to_srt');
            data.append('target_language', 'ch_sim');
            const result = await fetch('/api/convert', { method: 'POST', body: data });
            return { http: result.status, body: await result.json() };
        });
        assert(queued.http === 200, '第一个等待任务未接收');
        created.add(queued.body.task_id);

        queuedPage = await page.context().newPage();
        queuedPage.on('dialog', dialog => dialog.accept());
        await queuedPage.goto(base);
        await queuedPage.evaluate(() => languageManager.updateLanguage('zh-CN'));
        await queuedPage.locator('#subtitleFile').setInputFiles('C:/ScriptGrid/test/sup/input.sup');
        await queuedPage.locator('#conversionType').selectOption('sup_to_srt');
        await queuedPage.locator('#targetLanguage').selectOption('ch_sim');
        const secondResponse = queuedPage.waitForResponse(response => response.url().endsWith('/api/convert') && response.request().method() === 'POST');
        await queuedPage.locator('#convertBtn').click();
        const second = await secondResponse;
        assert(second.status() === 200, '第二个等待位置不可用');
        const secondId = (await second.json()).task_id;
        created.add(secondId);
        await queuedPage.waitForFunction(() => currentSupTask?.lastPayload?.status === 'queued');
        const queuedState = await queuedPage.evaluate(() => currentSupTask.lastPayload);
        assert(queuedState.queue_position === 2, '排队位置应为 2');
        await screenshot(queuedPage, 'edge-queued-position-two');

        const fullPage = await page.context().newPage();
        fullPage.on('dialog', dialog => dialog.accept());
        await fullPage.goto(base);
        await fullPage.locator('#subtitleFile').setInputFiles('C:/ScriptGrid/test/sup/input.sup');
        await fullPage.locator('#conversionType').selectOption('sup_to_srt');
        const fullResponse = fullPage.waitForResponse(response => response.url().endsWith('/api/convert') && response.request().method() === 'POST');
        await fullPage.locator('#convertBtn').click();
        assert((await fullResponse).status() === 429, '队列满应返回 429');
        await fullPage.locator('#messageArea.alert-warning').waitFor();
        assert(await fullPage.locator('#convertBtn').isEnabled(), '队列满后控件未恢复');
        await screenshot(fullPage, 'edge-queue-full');
        await fullPage.close();

        await queuedPage.locator('#cancelConversionBtn').focus();
        await queuedPage.keyboard.press('Enter');
        await queuedPage.waitForFunction(() => !taskStateManager.isTaskRunning);
        assert((await queuedPage.locator('#messageArea').textContent()).includes('已取消'), '排队取消终态未显示');
        await screenshot(queuedPage, 'edge-queued-cancelled');
        await queuedPage.close();
        queuedPage = null;
        await page.request.post(`${base}/api/cancel/${queued.body.task_id}`);
        assert((await state(queued.body.task_id)).status === 'cancelled', 'API 排队取消失败');
        evidence.steps.push('真实第二排队位置、HTTP 429、队列满 UI、排队取消通过');

        await page.locator('#cancelConversionBtn').click();
        await page.waitForFunction(() => !taskStateManager.isTaskRunning, null, { timeout: 30000 });
        assert((await page.locator('#messageArea').textContent()).includes('cancelled'), '运行取消终态未显示');
        assert(await page.locator('#convertBtn').isEnabled(), '运行取消后控件未恢复');
        assert((await state(runningId)).status === 'cancelled', '后端运行取消失败');
        await screenshot(page, 'edge-running-cancelled');
        evidence.steps.push('运行中协作取消、后端终态和控件恢复通过');

        await page.locator('#langSwitchBtn').click();
        for (const item of [
            { file: 'short-valid.sup', kind: 'sup_to_srt', suffix: 'srt', warning: false },
            { file: 'short-partial.sup', kind: 'sup_to_excel', suffix: 'xlsx', warning: true }
        ]) {
            await page.locator('#subtitleFile').setInputFiles(output + item.file);
            await page.locator('#conversionType').selectOption(item.kind);
            await page.locator('#targetLanguage').selectOption('ch_sim');
            const resultResponse = page.waitForResponse(response => response.url().endsWith('/api/convert') && response.request().method() === 'POST');
            const outputDownload = page.waitForEvent('download', { timeout: 30000 });
            await page.locator('#convertBtn').click();
            const id = (await (await resultResponse).json()).task_id;
            created.add(id);
            const artifact = await outputDownload;
            await artifact.saveAs(output + 'edge-' + item.file + '.' + item.suffix);
            await page.waitForFunction(() => !taskStateManager.isTaskRunning);
            const message = await page.locator('#messageArea').textContent();
            if (item.warning) {
                assert(await page.locator('#messageArea.alert-warning').isVisible(), '部分失败应显示警告而非成功');
                assert(message.includes('1') && message.includes('处理失败'), '部分失败未包含帧数');
            } else {
                assert(await page.locator('#messageArea.alert-success').isVisible(), '有效 SUP 未完整成功');
            }
            const expired = await page.request.get(`${base}/api/download/${id}`);
            assert(expired.status() === 404, '下载结束后再次访问应为 404');
            await screenshot(page, item.warning ? 'edge-partial-ocr-warning' : 'edge-sup-download-success');
            evidence.steps.push({ conversion: item.kind, filename: artifact.suggestedFilename(), warning: item.warning, message });
        }
        evidence.pageErrors = errors;
        assert(errors.length === 0, '页面出现未捕获 JS 错误');
        evidence.passed = true;
        return evidence;
    } catch (error) {
        evidence.passed = false;
        evidence.error = String(error);
        evidence.pageErrors = errors;
        try { await screenshot(page, 'edge-verification-failure'); } catch (_) {}
        return evidence;
    } finally {
        await page.context().setOffline(false);
        for (const id of created) {
            try { await page.request.post(`${base}/api/cancel/${id}`); } catch (_) {}
        }
        if (queuedPage) await queuedPage.close().catch(() => {});
    }
}
