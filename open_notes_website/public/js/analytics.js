/**
 * Google Analytics, Microsoft Clarity and the banner that asks about them, for
 * every website on this bench. One tag in a site's head sets it up:
 *
 *   <script defer src="/assets/open_notes_website/js/analytics.js"
 *     data-projects='[["/pos"], ["/", "G-…", "clarity id"]]'
 *     data-privacy="/privacy" data-quiet="/play" data-note="…"></script>
 *
 * data-projects: [path, Google ID, Clarity ID]. The first path that fits wins,
 * and one without IDs loads nothing. data-quiet: a page where the banner would
 * be in the way; it is never asked there.
 *
 * - Asked first: Europe, the UK and California, going by the device's own time
 *   zone, and anyone whose zone says nothing. Nobody's address is looked up.
 *   Until they accept, Google gets cookieless pings and Clarity doesn't load.
 * - Everywhere else both start by themselves. [data-analytics-choices] reopens
 *   the banner, so each privacy page needs one.
 * - Never: anyone signed in to the site (us), or whose browser asks sites not to track.
 * The privacy pages describe exactly this; change them together.
 */
(function () {
	var tag = document.currentScript.dataset;
	var path = location.pathname;
	function under(start) { return start === '/' || path === start || path.indexOf(start + '/') === 0; }
	var project = JSON.parse(tag.projects || '[]').filter(function (p) { return under(p[0]); })[0] || [];
	var GA_ID = project[1], CLARITY_ID = project[2];
	var KEY = 'on-analytics-consent'; // 'accepted' | 'refused'

	function ready(run) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run(); }

	// A privacy page nobody can find is no use. Pages with their own link are left alone.
	ready(function () {
		var last = tag.privacy && path !== tag.privacy && !document.querySelector('a[href="' + tag.privacy + '"]') && Array.from(document.querySelectorAll('footer a')).pop();
		if (!last) return;
		var link = document.createElement('a');
		link.className = last.className;
		link.href = tag.privacy;
		link.textContent = 'Privacy';
		last.after(link);
	});

	if (!GA_ID && !CLARITY_ID) return;
	if (/(^|; )user_id=(?!Guest)[^;]/.test(document.cookie)) return;

	function read() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
	function write(value) { try { localStorage.setItem(KEY, value); } catch (e) { /* asked again next time */ } }

	window.dataLayer = window.dataLayer || [];
	function gtag() { window.dataLayer.push(arguments); }
	window.gtag = window.gtag || gtag;
	var started = false, granted = false;
	// Consent has to be there before the first page view: Google leaves views sent without it out of its reports.
	function start(consent) {
		if (started) return gtag('consent', 'update', { analytics_storage: consent });
		started = true;
		gtag('consent', 'default', { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: consent });
		if (!GA_ID) return;
		gtag('js', new Date());
		gtag('config', GA_ID, { allow_google_signals: false, allow_ad_personalization_signals: false });
		add('https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_ID));
	}
	function add(address) {
		var script = document.createElement('script');
		script.async = true;
		script.src = address;
		document.head.appendChild(script);
	}
	function grant() {
		start('granted');
		granted = true;
		if (!CLARITY_ID || window.clarity) return;
		window.clarity = function () { (window.clarity.q = window.clarity.q || []).push(arguments); };
		window.clarity('consentv2', { ad_Storage: 'denied', analytics_Storage: 'granted' });
		add('https://www.clarity.ms/tag/' + encodeURIComponent(CLARITY_ID));
	}

	var banner;
	function show(focus) {
		banner = banner || build();
		banner.hidden = false;
		if (focus) banner.querySelector('button').focus();
	}
	function choose(value) {
		write(value);
		if (banner) banner.hidden = true;
		if (value === 'accepted') return grant();
		// Clarity can't be stopped once running; a reload starts the page without it.
		if (granted) location.reload();
	}

	var STYLE =
		'.on-consent{--s:var(--on-surface,#fff);--t:var(--on-text,#1d1d1f);--b:var(--on-border,rgba(0,0,0,.14));--a:var(--on-accent,#1d1d1f);--o:var(--on-on-accent,#fbfbfd);' +
		'position:fixed;left:16px;right:16px;bottom:16px;z-index:1000;max-width:560px;margin:0 auto;box-sizing:border-box;padding:20px;border-radius:20px;background:var(--s);color:var(--t);border:1px solid var(--b);box-shadow:0 8px 32px rgba(0,0,0,.12);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;text-align:left}' +
		'@media (prefers-color-scheme:dark){.on-consent{--s:var(--on-surface,#1d1d1f);--t:var(--on-text,#f5f5f7);--b:var(--on-border,rgba(255,255,255,.16));--a:var(--on-accent,#f5f5f7);--o:var(--on-on-accent,#1d1d1f)}}' +
		'.on-consent[hidden]{display:none}.on-consent p{margin:0 0 16px;color:inherit;font:inherit}.on-consent a{color:inherit;text-decoration:underline;text-underline-offset:2px}' +
		'.on-consent div{display:flex;gap:12px;flex-wrap:wrap}.on-consent button{min-height:44px;padding:0 22px;border-radius:980px;font:inherit;font-weight:600;cursor:pointer;border:1px solid var(--b);background:transparent;color:var(--t)}' +
		'.on-consent .on-consent-accept{background:var(--a);color:var(--o);border-color:transparent}.on-consent button:focus-visible{outline:2px solid var(--a);outline-offset:3px}';
	function build() {
		var style = document.createElement('style');
		style.textContent = STYLE;
		document.head.appendChild(style);
		var box = document.createElement('div');
		box.className = 'on-consent';
		box.setAttribute('role', 'region');
		box.setAttribute('aria-label', 'Analytics choice');
		box.innerHTML = '<p></p><div><button type="button" class="on-consent-accept">Accept</button><button type="button">Refuse</button></div>';
		var words = box.querySelector('p');
		words.textContent = 'This website uses Google Analytics and Microsoft Clarity to see how people find and use it. ' + (tag.note ? tag.note + ' ' : '');
		if (tag.privacy) {
			var link = document.createElement('a');
			link.href = tag.privacy;
			link.textContent = 'Privacy';
			words.appendChild(link);
		}
		var buttons = box.querySelectorAll('button');
		buttons[0].addEventListener('click', function () { choose('accepted'); });
		buttons[1].addEventListener('click', function () { choose('refused'); });
		document.body.appendChild(box);
		return box;
	}

	function isAskedFirst() {
		var zone = '';
		try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* not known */ }
		return !zone || /^(UTC|GMT|Etc\/|Europe\/|Arctic\/|Atlantic\/(Canary|Madeira|Azores|Reykjavik|Faroe|Faeroe)|Asia\/(Nicosia|Famagusta)|Africa\/Ceuta|America\/Los_Angeles|US\/Pacific|GB|Eire|Portugal|Poland|Iceland|CET|EET|MET|WET)/.test(zone);
	}

	var stored = read();
	var saysNo = navigator.doNotTrack === '1' || navigator.globalPrivacyControl;
	ready(function () {
		document.addEventListener('click', function (event) {
			var opener = event.target.closest && event.target.closest('[data-analytics-choices]');
			if (opener) { event.preventDefault(); show(true); }
		});
		if (stored === 'accepted') return grant();
		if (saysNo) return;
		if (stored !== 'refused' && !isAskedFirst()) return grant(); // not remembered: nobody answered
		start('denied');
		if (stored !== 'refused' && !(tag.quiet && under(tag.quiet))) show();
	});
})();
