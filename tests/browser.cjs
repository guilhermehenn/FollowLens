// Verificação opcional da interface com Node.js e Playwright. Só usa contas fictícias.
'use strict';

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { mkdtempSync, rmSync, writeFileSync } = require('node:fs');
const { tmpdir } = require('node:os');
const { join, resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const playwright = require('playwright-core');

const script = resolve(process.env.FOLLOWLENS_SCRIPT || join(__dirname, '..', 'followlens.py'));
const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const display = 'Íris & Cia </template></noscript><tag-falsa> &amp;';
const tabs = ['seguem', 'sigo', 'amigos', 'pendentes'];

function fixtures(folder) {
  function report(name, source) {
    const file = join(folder, name + '.html');
    execFileSync(python, ['-I', '-B', '-X', 'utf8', script, source, '-o', file], { cwd: folder });
    return pathToFileURL(file).href;
  }
  function list(name, value) {
    writeFileSync(join(folder, name + '.json'), JSON.stringify(value));
  }
  const demo = report('demo', '--demo');
  list('close_friends', [{ username: 'perfil_teste', name: display }]);
  list('pending_follow_requests', []);
  const partial = report('parcial', folder);
  list('followers', Array.from({ length: 2051 }, (_, i) => 'perfil_' + i));
  list('following', ['outra_conta']);
  list('pending_follow_requests', [
    { username: 'sem_data', name: 'Ana' },
    { username: 'datado', timestamp: 1735689600, name: 'João' }
  ]);
  const urls = { demo, partial, full: report('completo', folder) };
  list('followers', ['mutuo']);
  list('following', ['mutuo']);
  list('close_friends', []);
  urls.pending = report('pedidos', folder);
  if (process.env.FOLLOWLENS_LARGE === '1') {
    list('followers', Array.from({ length: 200000 }, (_, i) => 'perfil_' + i));
    for (const name of ['following', 'close_friends', 'pending_follow_requests']) list(name, []);
    urls.large = report('limite', folder);
  }
  return urls;
}

async function checkDemo(page, url) {
  await page.goto(url);
  await page.waitForSelector('html.js');
  assert.equal(await page.locator('li').count(), 25);
  assert.equal(await page.locator('a.profile').count(), 0);
  await page.locator('.top-pager [data-go="1"]').click();
  assert.equal(await page.textContent('#range'), '26–50 de 166');
  await page.keyboard.press('/');
  assert(await page.locator('#query').evaluate(node => node === document.activeElement));
  await page.fill('#query', '@luna.norte_30');
  assert.equal(await page.locator('li').count(), 1);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('li').count(), 25);
  for (const [size, count] of [['50', 50], ['100', 100], ['0', 166], ['25', 25]]) {
    await page.selectOption('#size', size);
    assert.equal(await page.locator('li').count(), count);
  }
  await page.locator('#theme').click();
  assert.equal(await page.getAttribute('html', 'data-theme'), 'light');
  await page.focus('#show-seguem');
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.getAttribute('#show-sigo', 'aria-selected'), 'true');
  await page.click('#show-amigos');
  await page.selectOption('#order', 'name');
  await page.fill('#query', 'iris');
  assert.equal(await page.locator('li').count(), 4);
  await page.click('#show-pendentes');
  assert.equal(await page.locator('li').count(), 5);
  await page.click('#show-amigos');
  assert.equal(await page.inputValue('#query'), 'iris');
  assert.equal(await page.inputValue('#order'), 'name');

  await page.fill('#query', 'sem resultado');
  assert(await page.isVisible('.empty'));
  await page.emulateMedia({ media: 'print' });
  await page.waitForFunction(() => document.querySelectorAll('li').length === 249);
  assert.equal(await page.locator('li:visible').count(), 249);
  await page.emulateMedia({ media: 'screen' });
  await page.waitForFunction(() => document.querySelectorAll('li').length === 0);
  assert(await page.isVisible('.empty'));
  await page.click('#reset');
  assert.equal(await page.locator('li').count(), 25);

  for (const width of [320, 375, 740, 820, 1024, 1440]) {
    await page.setViewportSize({ width, height: 820 });
    for (const tab of tabs) {
      await page.click('#show-' + tab);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), tab + ' ' + width);
    }
  }
}

async function checkProfiles(page, urls) {
  await page.goto(urls.partial);
  assert.equal(await page.getAttribute('#show-amigos', 'aria-selected'), 'true');
  assert.equal(await page.textContent('.extra bdi'), display);
  assert.equal(await page.locator('tag-falsa').count(), 0);
  await page.click('#show-seguem');
  assert(await page.isVisible('#seguem .list-empty'));
  assert(await page.isHidden('.toolbar'));
  await page.click('#show-pendentes');
  assert.match(await page.textContent('#pendentes .list-empty'), /não tinha pedidos/);
  await page.goto(urls.full);
  await page.selectOption('#order', 'za');
  assert.equal(await page.locator('li').first().getAttribute('data-u'), 'perfil_2050');
  await page.selectOption('#size', '0');
  await page.waitForFunction(() => document.querySelectorAll('li').length === 2051);
  await page.evaluate(() => {
    const order = document.querySelector('#order');
    order.value = 'az';
    order.dispatchEvent(new Event('change'));
    const query = document.querySelector('#query');
    query.value = '@perfil_2050';
    query.dispatchEvent(new Event('input'));
  });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  assert.equal(await page.locator('li').count(), 1);
  assert.equal(await page.getAttribute('a.profile', 'href'), 'https://www.instagram.com/perfil_2050/');
  assert.equal(await page.getAttribute('a.profile', 'target'), '_blank');
  assert.equal(await page.getAttribute('a.profile', 'rel'), 'noopener noreferrer');
  await page.setViewportSize({ width: 320, height: 800 });
  await page.focus('#show-seguem');
  await page.keyboard.press('ArrowUp');
  assert.equal(await page.getAttribute('#show-pendentes', 'aria-selected'), 'true');
  await page.selectOption('#order', 'oldest');
  assert.equal(await page.locator('li').last().getAttribute('data-u'), 'sem_data');
  assert.equal(await page.textContent('.request-hour'), ' · 21:00');
  await page.fill('#query', 'joao');
  assert.equal(await page.locator('li').count(), 1);
  await page.fill('#query', '@joao');
  assert(await page.isVisible('.empty'));
}

async function checkNavigation(page, url) {
  await page.goto(url + '#amigos');
  await page.waitForSelector('#show-amigos[aria-selected="true"]');
  await page.goto(url + '#sigo');
  await page.waitForSelector('#show-sigo[aria-selected="true"]');
  await page.click('#show-seguem');
  assert.equal(new URL(page.url()).hash, '#seguem');
  await page.goBack();
  await page.waitForSelector('#show-sigo[aria-selected="true"]');
  await page.goForward();
  await page.waitForSelector('#show-seguem[aria-selected="true"]');
  await page.reload();
  await page.waitForSelector('#show-seguem[aria-selected="true"]');

  for (const card of await page.locator('.category').all()) {
    const visible = await card.locator('.clabel').textContent();
    assert((await card.getAttribute('aria-label')).includes(visible));
  }
  await page.click('.top-pager [data-go="1"]');
  const link = page.locator('a.profile').first();
  const href = await link.getAttribute('href');
  assert((await link.getAttribute('aria-label')).includes('Ver perfil'));
  await link.focus();
  await page.emulateMedia({ media: 'print' });
  await page.waitForFunction(() => document.querySelectorAll('li').length === 2055);
  await page.emulateMedia({ media: 'screen' });
  await page.waitForFunction(previous => document.activeElement.href === previous, href);
  assert.equal(await page.textContent('#range'), '26–50 de 2.051');
  await page.fill('#query', 'perfil_105');
  await page.focus('#clear');
  await page.keyboard.press('Escape');
  assert.equal(await page.inputValue('#query'), '');
  assert(await page.locator('#query').evaluate(node => node === document.activeElement));
}

async function checkUsability(page, urls) {
  await page.setViewportSize({ width: 375, height: 760 });
  await page.goto(urls.demo + '#sigo');
  await page.waitForSelector('#show-sigo[aria-selected="true"]');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const visible = selector => page.locator(selector).evaluate(node => {
    const rect = node.getBoundingClientRect();
    return rect.height > 0 && rect.top >= 0 && rect.bottom <= innerHeight;
  });
  for (const selector of ['#active-title', '#query', '#size', '.print-note']) {
    assert(await visible(selector), selector);
  }
  assert.equal(await page.textContent('#active-title'), 'Sigo, mas não me seguem');
  await page.click('.top-pager [data-go="1"]');
  await page.click('#show-seguem');
  await page.focus('#size');
  const order = await page.inputValue('#order');
  for (const value of ['50', '100', '0']) {
    await page.selectOption('#size', value);
    assert(await page.locator('#size').evaluate(node => node === document.activeElement));
  }
  assert.equal(await page.inputValue('#order'), order);
  await page.click('#to-controls');
  assert(await page.locator('#query').evaluate(node => node === document.activeElement));
  await page.click('#show-sigo');
  assert.equal(await page.inputValue('#size'), '25');
  assert.equal(await page.textContent('#range'), '26–42 de 42');
  await page.click('#show-seguem');
  assert.equal(await page.inputValue('#size'), '0');
  await page.reload();
  assert.equal(await page.inputValue('#size'), '25');
  const preserved = await page.locator('#show-seguem').evaluate(tab =>
    [['altKey', 'ArrowLeft'], ['ctrlKey', 'Home'], ['metaKey', 'ArrowRight'], ['shiftKey', 'End']]
      .every(([key, action]) => tab.dispatchEvent(new KeyboardEvent('keydown', {
        key: action, [key]: true, cancelable: true, bubbles: true
      })))
  );
  assert(preserved);
  assert.equal(await page.getAttribute('#show-seguem', 'aria-selected'), 'true');
  await page.setViewportSize({ width: 320, height: 480 });
  await page.goto(urls.pending);
  await page.waitForSelector('#show-pendentes[aria-selected="true"]');
  assert((await page.textContent('#active-title')).includes('UTC−03:00'));
  assert(await page.isVisible('.label-date'));
  await page.fill('#query', 'sem resultados');
  assert(await page.isVisible('.print-note'));
  await page.click('#back');
  assert(await visible(':focus'));
  await page.goto(urls.pending + '#amigos');
  await page.waitForSelector('#show-amigos[aria-selected="true"]');
  assert(await page.isVisible('#amigos .list-empty'));
}

async function checkLarge(page, url) {
  await page.goto(url);
  await page.waitForSelector('html.js');
  await page.evaluate(() => document.fonts.ready);
  assert.equal(await page.textContent('#show-seguem .amount'), '200.000');
  assert.equal(await page.locator('li').count(), 25);
  for (const width of [320, 375, 760, 761, 959, 960, 961, 1024, 1041, 1440]) {
    await page.setViewportSize({ width, height: 820 });
    const lines = await page.locator('#show-seguem .amount').evaluate(node =>
      Math.round(node.offsetHeight / parseFloat(getComputedStyle(node).lineHeight))
    );
    assert.equal(lines, 1, 'Quebra na contagem em ' + width + ' px');
  }
  await page.fill('#query', '@perfil_199999');
  assert.equal(await page.locator('li').count(), 1);
}

async function checkBrowser(engine, urls) {
  const browser = await engine.launch({ executablePath: process.env.BROWSER_PATH });
  const errors = [];
  try {
    for (const javaScriptEnabled of [true, false]) {
      const page = await browser.newPage({ javaScriptEnabled, colorScheme: 'dark', reducedMotion: 'reduce' });
      page.setDefaultTimeout(10000);
      page.on('pageerror', error => errors.push(error.message));
      await page.route(/^https?:/, route => {
        errors.push('Acesso externo inesperado');
        return route.abort();
      });
      if (javaScriptEnabled) {
        await checkDemo(page, urls.demo);
        await checkNavigation(page, urls.full);
        await checkProfiles(page, urls);
        await checkUsability(page, urls);
        if (urls.large) await checkLarge(page, urls.large);
      } else {
        await page.goto(urls.demo);
        assert.equal(await page.locator('.listing:visible').count(), 4);
        assert.equal(await page.locator('li:visible').count(), 249);
        assert(await page.isHidden('.toolbar'));
        await page.goto(urls.full);
        assert.equal(await page.locator('a.profile:visible').count(), 2055);
        assert.equal(await page.textContent('#amigos bdi'), display);
      }
      await page.close();
    }
    assert.deepEqual(errors, []);
    console.log(engine.name(), browser.version(), 'OK');
  } finally {
    await browser.close();
  }
}

async function main() {
  const folder = mkdtempSync(join(tmpdir(), 'FollowLens QA '));
  try {
    const urls = fixtures(folder);
    const engines = process.argv.slice(2);
    for (const name of engines.length ? engines : ['firefox']) {
      await checkBrowser(playwright[name], urls);
    }
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
