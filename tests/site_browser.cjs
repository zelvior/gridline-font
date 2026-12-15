/* Real-browser smoke checks for the static site. No network or analytics. */
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright-core');

const root = path.resolve(__dirname, '..');
const mime = {'.html':'text/html; charset=utf-8', '.css':'text/css', '.js':'text/javascript', '.woff2':'font/woff2', '.svg':'image/svg+xml', '.webp':'image/webp', '.jpg':'image/jpeg', '.zip':'application/zip'};
const server = http.createServer((req, res) => {
  const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
  if (!pathname.startsWith('/gridline-font/')) { res.writeHead(404); res.end('Wrong base path'); return; }
  const relative = pathname.slice('/gridline-font'.length);
  const name = path.resolve(root, '.' + (relative === '/' ? '/index.html' : relative));
  if (!name.startsWith(root + path.sep)) { res.writeHead(403); res.end(); return; }
  fs.readFile(name, (error, data) => {
    if (error) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, {'Content-Type': mime[path.extname(name)] || 'application/octet-stream'});
    res.end(data);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const executablePath = process.env.CHROME_PATH || '/usr/bin/google-chrome';
  let browser;
  try {
    browser = await chromium.launch({executablePath, args:['--no-sandbox'], headless:true});
    fs.mkdirSync(path.join(root, 'build/site-screenshots'), {recursive:true});
    for (const [label, viewport] of [['desktop', {width:1440,height:900}], ['tablet', {width:768,height:1024}], ['mobile', {width:390,height:844}], ['narrow', {width:320,height:720}]]) {
      const page = await browser.newPage({viewport, deviceScaleFactor:1});
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('response', response => { if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`); });
      await page.goto(origin + '/gridline-font/', {waitUntil:'networkidle'});
      await page.evaluate(async () => {
        await document.fonts.load('16px "GridLine"', 'GridLine');
        await document.fonts.load('16px "GridLine Variable"', 'GridLine');
        await document.fonts.ready;
      });
      assert(await page.evaluate(() => document.fonts.check('16px "GridLine"')));
      assert(await page.evaluate(() => document.fonts.check('16px "GridLine Variable"')));
      const widths = await page.evaluate(() => {
        const el = document.createElement('span');
        Object.assign(el.style, {fontFamily: '"GridLine Variable"', fontSize: '48px', display: 'inline-block'});
        document.body.append(el);
        const measure = (text, features) => {
          el.style.fontFeatureSettings = features; el.textContent = text;
          return el.getBoundingClientRect().width;
        };
        const result = {one: measure('1111', 'normal'), eight: measure('8888', 'normal'),
          tabOne: measure('1111', '"tnum" 1'), tabEight: measure('8888', '"tnum" 1')};
        el.remove(); return result;
      });
      assert(Math.abs(widths.tabOne - widths.tabEight) < 0.1, `${label}: tabular digits ${JSON.stringify(widths)}`);
      assert(Math.abs(widths.one - widths.eight) > 1, `${label}: proportional digits ${JSON.stringify(widths)}`);
      const layout = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth - window.innerWidth,
        elements: [...document.querySelectorAll('body *')].map(el => ({
          tag: el.tagName, cls: el.className, text: (el.textContent || '').trim().slice(0, 55),
          right: Math.round(el.getBoundingClientRect().right), width: el.clientWidth, scroll: el.scrollWidth
        })).filter(el => el.right > window.innerWidth + 1 || (el.width && el.scroll > el.width + 1)).slice(0, 25)
      }));
      assert.equal(layout.overflow <= 0, true, `${label}: horizontal overflow ${JSON.stringify(layout)}`);
      const headline = await page.evaluate(() => {
        const hero = document.querySelector('.hero').getBoundingClientRect();
        const range = document.createRange(); range.selectNodeContents(document.querySelector('h1'));
        const text = range.getBoundingClientRect();
        return {left: text.left, right: text.right, heroLeft: hero.left, heroRight: hero.right};
      });
      assert(headline.left >= headline.heroLeft && headline.right <= headline.heroRight + 1,
             `${label}: headline is clipped ${JSON.stringify(headline)}`);
      const initialTester = await page.locator('#type-input').evaluate(el => ({
        clientHeight: el.clientHeight, scrollHeight: el.scrollHeight,
        fontSize: parseFloat(getComputedStyle(el).fontSize)
      }));
      assert(initialTester.scrollHeight <= initialTester.clientHeight + 1,
             `${label}: initial sample is clipped ${JSON.stringify(initialTester)}`);
      assert.equal(initialTester.fontSize, viewport.width <= 650 ? 38 : 64);
      assert.equal((await page.locator('#character-count').textContent()).trim(), '28 / 200');
      await page.locator('#type-input').fill('Long text '.repeat(20));
      assert.equal((await page.locator('#character-count').textContent()).trim(), '200 / 200');
      const longTester = await page.locator('#type-input').evaluate(el => ({
        height: el.getBoundingClientRect().height, scrollHeight: el.scrollHeight
      }));
      assert(longTester.height <= viewport.height * 0.65 + 3,
             `${label}: tester grows past its viewport cap ${JSON.stringify(longTester)}`);
      await page.locator('#reset-test').click();
      assert.equal((await page.locator('#character-count').textContent()).trim(), '28 / 200');
      const download = await page.request.get(origin + '/gridline-font/downloads/GridLine-Family.zip');
      assert.equal(download.status(), 200);
      assert.match(download.headers()['content-type'], /application\/zip/);
      assert.match(await page.title(), /GridLine/);
      await page.screenshot({path:path.join(root, `build/site-screenshots/${label}.png`), fullPage:true});
      await page.locator('#type-input').fill('YOUR TEXT');
      await page.locator('#width-range').fill('75');
      await page.locator('#slant-range').fill('-12');
      await page.locator('#small-caps').check();
      await page.locator('#tabular-nums').check();
      assert.equal(await page.locator('#type-input').inputValue(), 'YOUR TEXT');
      assert.match(await page.locator('#type-input').evaluate(el => el.style.fontVariationSettings), /"wdth" 75.*"slnt" -12/);
      assert.match(await page.locator('#type-input').evaluate(el => el.style.fontFeatureSettings), /"smcp"(?: 1)?/);
      assert.match(await page.locator('#type-input').evaluate(el => el.style.fontFeatureSettings), /"tnum"(?: 1)?/);
      await page.locator('#reset-test').click();
      assert.equal(await page.locator('#type-input').inputValue(), 'The future is\nlooking sharp.');
      assert.equal(await page.locator('#width-range').inputValue(), '100');
      assert.equal(await page.locator('#tabular-nums').isChecked(), false);
      for (const [provider, expected] of [['githack','rawcdn.githack.com'], ['pages','zelvior.github.io'], ['jsdelivr','cdn.jsdelivr.net']]) {
        const button = page.locator(`[data-provider="${provider}"]`);
        await button.click();
        assert.equal(await button.getAttribute('aria-pressed'), 'true');
        assert.match(await page.locator('#cdn-code').textContent(), new RegExp(expected.replaceAll('.', '\\.')));
      }
      await page.locator('details').first().locator('summary').click();
      assert.equal(await page.locator('details').first().evaluate(el => el.open), true);
      assert.deepEqual(errors, [], `${label}: resource or script errors`);
      console.log(`${label}: font loading, layout, controls and navigation passed`);
      await page.close();
    }
    // The page must remain usable when web fonts are blocked or unavailable.
    const fallback = await browser.newPage({viewport:{width:320,height:720}});
    await fallback.route('**/*.woff2', route => route.abort());
    await fallback.goto(origin + '/gridline-font/', {waitUntil:'networkidle'});
    const fallbackLayout = await fallback.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - innerWidth,
      tester: document.querySelector('#type-input').getBoundingClientRect().width
    }));
    assert(fallbackLayout.overflow <= 0 && fallbackLayout.tester > 0,
           `font fallback layout: ${JSON.stringify(fallbackLayout)}`);
    await fallback.locator('#type-input').fill('Fallback remains usable');
    assert.equal((await fallback.locator('#character-count').textContent()).trim(), '23 / 200');
    await fallback.emulateMedia({forcedColors:'active', reducedMotion:'reduce'});
    const highContrast = await fallback.locator('.outline').first().evaluate(el => ({
      color: getComputedStyle(el).color,
      stroke: getComputedStyle(el).webkitTextStrokeWidth
    }));
    assert.notEqual(highContrast.color, 'rgba(0, 0, 0, 0)', 'outline heading must remain visible in forced colors');
    assert.equal(highContrast.stroke, '0px');
    await fallback.close();
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => {
  console.error(error);
  // Expose actionable diagnostics in GitHub's check annotations as well as logs.
  if (process.env.GITHUB_ACTIONS) console.log('::error title=Site browser test::' + String(error.stack || error).replaceAll('%', '%25').replaceAll('\r', '%0D').replaceAll('\n', '%0A'));
  process.exitCode = 1;
});
