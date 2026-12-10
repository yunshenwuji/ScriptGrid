async (page) => {
  page.on('dialog', dialog => dialog.accept());
  // 固定中文界面、清除 tab 记忆，并标记更新日志为已读，避免自动弹窗遮挡页面
  await page.evaluate(async () => {
    localStorage.setItem('scriptgrid-language', 'zh-CN');
    localStorage.removeItem('scriptgrid-tab');
    try {
      const response = await fetch('/static/data/changelog.json');
      const data = await response.json();
      localStorage.setItem('scriptgrid-changelog-viewed-version', data.current_version);
    } catch (e) {
      // 读取失败时用不会落后的版本号兜底
      localStorage.setItem('scriptgrid-changelog-viewed-version', '999.0.0');
    }
  });
  await page.reload();
  await page.waitForLoadState('networkidle');
  // 打轴与检查有独立 tab，其余转换在格式转换 tab
  const tabSelector = '{{CONV_TYPE}}' === 'auto_narration_timing' ? '#tabTiming'
    : '{{CONV_TYPE}}' === 'narration_check' ? '#tabCheck' : '#tabConvert';
  await page.locator(tabSelector).click();
  await page.locator('#subtitleFile').setInputFiles('{{INPUT_PATH}}');
  await page.waitForTimeout(500);
  if (tabSelector === '#tabConvert') {
    await page.getByLabel('选择转换类型').selectOption('{{CONV_TYPE}}');
  }
  await page.getByRole('button', { name: '开始处理' }).click();
  const maxWait = 600000;
  const start = Date.now();
  while (Date.now() - start < maxWait) {
    await page.waitForTimeout(5000);
    const success = await page.locator('.alert-success').count();
    const error = await page.locator('.alert-danger').count();
    if (success > 0) break;
    if (error > 0) {
      const errorText = await page.locator('.alert-danger').textContent();
      return 'ERROR:' + errorText.trim();
    }
  }
  if (Date.now() - start >= maxWait) return 'TIMEOUT';
  const elapsed = Math.round((Date.now() - start) / 1000);
  return 'SUCCESS:' + elapsed + 's';
}
