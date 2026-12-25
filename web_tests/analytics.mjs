/**
 * What public/js/analytics.js loads, for whom. Every address is faked: nothing leaves this computer.
 *   node web_tests/analytics.mjs <folder that has node_modules/playwright>
 */
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const { chromium } = createRequire(resolve(process.argv[2] ?? '.', 'x.js'))('playwright');
const SCRIPT = readFileSync(new URL('../open_notes_website/public/js/analytics.js', import.meta.url), 'utf8');
const PROJECTS = [['/games/rager/play', 'G-GAME', ''], ['/games/rager', 'G-GAME', 'claritygame'], ['/pos'], ['/', 'G-HOME', 'clarityhome']];
const PAGE = `<!doctype html><script defer src="/a.js" data-privacy="/privacy" data-quiet="/games/rager/play" data-projects='${JSON.stringify(PROJECTS)}'></script>
<body>Hello <a href="#" data-analytics-choices>Change</a><footer><a href="/x" id="keep">Made by Adam</a></footer>`;

const browser = await chromium.launch();
async function visit({ zone = 'Africa/Lusaka', path = '/', init, cookie, page: html = PAGE } = {}) {
	const context = await browser.newContext({ timezoneId: zone });
	if (init) await context.addInitScript(init);
	if (cookie) await context.addCookies([{ ...cookie, url: 'https://site.test' }]);
	const asked = [];
	await context.route('**/*', (route) => {
		const url = new URL(route.request().url());
		if (url.host === 'site.test') return route.fulfill(url.pathname === '/a.js' ? { contentType: 'text/javascript', body: SCRIPT } : { contentType: 'text/html', body: html });
		asked.push(url.href);
		return route.fulfill({ contentType: 'text/javascript', body: '' });
	});
	const page = await context.newPage();
	await page.goto('https://site.test' + path, { waitUntil: 'networkidle' });
	return {
		page, asked,
		google: () => asked.filter((u) => u.includes('googletagmanager')).map((u) => new URL(u).searchParams.get('id')),
		clarity: () => asked.filter((u) => u.includes('clarity.ms')).map((u) => u.split('/').pop()),
		banner: () => page.getByRole('region', { name: 'Analytics choice' }).isVisible(),
		consent: () => page.evaluate(() => (window.dataLayer || []).filter((d) => d[0] === 'consent').map((d) => d[2].analytics_storage)),
		again: async () => { asked.length = 0; await page.reload({ waitUntil: 'networkidle' }); },
	};
}
const tests = {
	async 'outside the asked places: both run, no banner'() {
		const v = await visit();
		assert.deepEqual([v.google(), v.clarity(), await v.banner()], [['G-HOME'], ['clarityhome'], false]);
		assert.deepEqual(await v.consent(), ['granted']); // from the start, or Google leaves the first page view out
	},
	async 'Europe, the UK, Switzerland, California and an unknown zone are asked, and Clarity waits'() {
		for (const zone of ['Europe/Paris', 'Europe/London', 'Europe/Zurich', 'Atlantic/Reykjavik', 'Asia/Nicosia', 'America/Los_Angeles', 'UTC']) {
			const v = await visit({ zone });
			assert.deepEqual([await v.banner(), v.clarity(), await v.consent()], [true, [], ['denied']], zone);
		}
	},
	async 'accept is remembered'() {
		const v = await visit({ zone: 'Europe/London' });
		await v.page.getByRole('button', { name: 'Accept' }).click();
		await v.page.waitForLoadState('networkidle');
		assert.deepEqual([await v.banner(), v.clarity()], [false, ['clarityhome']]);
		await v.again();
		assert.deepEqual([await v.banner(), v.clarity()], [false, ['clarityhome']]);
	},
	async 'refuse is remembered, and can be changed'() {
		const v = await visit({ zone: 'Europe/London' });
		await v.page.getByRole('button', { name: 'Refuse' }).click();
		await v.again();
		assert.deepEqual([await v.banner(), v.clarity(), await v.consent()], [false, [], ['denied']]);
		await v.page.getByText('Change').click();
		assert.equal(await v.banner(), true);
	},
	async 'changing accept to refuse stops Clarity'() {
		const v = await visit();
		await v.page.getByText('Change').click();
		v.asked.length = 0;
		await Promise.all([v.page.waitForEvent('load'), v.page.getByRole('button', { name: 'Refuse' }).click()]);
		await v.page.waitForLoadState('networkidle');
		assert.deepEqual([v.clarity(), await v.consent()], [[], ['denied']]);
	},
	async 'each project gets its own IDs, and the game no recording and no banner'() {
		const landing = await visit({ path: '/games/rager' });
		assert.deepEqual([landing.google(), landing.clarity()], [['G-GAME'], ['claritygame']]);
		const game = await visit({ path: '/games/rager/play', zone: 'Europe/Paris' });
		assert.deepEqual([game.google(), game.clarity(), await game.banner()], [['G-GAME'], [], false]);
	},
	async 'the till loads nothing at all'() {
		for (const path of ['/pos', '/pos/x']) assert.deepEqual((await visit({ path })).asked, []);
		assert.deepEqual((await visit({ path: '/position' })).google(), ['G-HOME']);
	},
	async 'someone who asked not to be tracked, or is signed in, loads nothing'() {
		assert.deepEqual((await visit({ init: "Object.defineProperty(Navigator.prototype,'globalPrivacyControl',{get:()=>true})" })).asked, []);
		assert.deepEqual((await visit({ init: "Object.defineProperty(Navigator.prototype,'doNotTrack',{get:()=>'1'})" })).asked, []);
		assert.deepEqual((await visit({ cookie: { name: 'user_id', value: 'me%40example.com' } })).asked, []);
		assert.deepEqual((await visit({ cookie: { name: 'user_id', value: 'Guest' } })).google(), ['G-HOME']);
	},
	async 'being let in by default is not an answer: a later wish not to be tracked wins'() {
		const v = await visit();
		await v.page.addInitScript("Object.defineProperty(Navigator.prototype,'globalPrivacyControl',{get:()=>true})");
		await v.again();
		assert.deepEqual(v.asked, []);
	},
	async 'a page without a privacy link gets one, and only one'() {
		const v = await visit();
		assert.equal(await v.page.locator('footer a[href="/privacy"]').count(), 1);
		assert.equal(await v.page.locator('#keep').count(), 1);
		const has = await visit({ page: PAGE.replace('</footer>', '<a href="/privacy">Privacy</a></footer>') });
		assert.equal(await has.page.locator('footer a[href="/privacy"]').count(), 1);
	},
};
const results = await Promise.all(Object.entries(tests).map(([name, run]) => run().then(() => [name], (error) => [name, error])));
for (const [name, error] of results) console.log(error ? `FAIL ${name}\n     ${String(error.message).slice(0, 400)}` : `ok   ${name}`);
await browser.close();
process.exit(results.some(([, error]) => error) ? 1 : 0);
