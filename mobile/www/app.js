(function () {
	var cfg = window.APP_CONFIG || {};
	var KEY = "ledgerx_server";
	var $ = function (id) { return document.getElementById(id); };
	var MESSAGES = {
		empty: "اكتب عنوان الخادم",
		invalid: "العنوان غير صحيح",
		scheme: "العنوان لازم يبدأ بـ http أو https",
		unreachable: "تعذّر الوصول إلى الخادم. تأكد من العنوان ومن اتصال الإنترنت",
	};

	var MARKS = {
		customer: '<rect x="10" y="6" width="44" height="52" rx="9" fill="#fff"/><circle cx="32" cy="36" r="14" fill="#0f766e"/><circle cx="32" cy="36" r="8" fill="#fff" opacity=".9"/><circle cx="20" cy="15" r="2.6" fill="#0f766e"/><circle cx="28" cy="15" r="2.6" fill="#0f766e"/>',
		driver: '<rect x="6" y="20" width="34" height="24" rx="5" fill="#fff"/><path d="M40 28h9l9 9v7H40z" fill="#fff"/><circle cx="18" cy="47" r="6" fill="#0f766e" stroke="#fff" stroke-width="3"/><circle cx="48" cy="47" r="6" fill="#0f766e" stroke="#fff" stroke-width="3"/>',
	};

	function read() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
	function write(value) { try { localStorage.setItem(KEY, value); } catch (e) { /* storage blocked: it just asks again next time */ } }

	function show(which) {
		["connecting", "form", "locked"].forEach(function (id) { $(id).hidden = id !== which; });
	}

	function showError(text) {
		var box = cfg.server ? $("locked-text") : $("error");
		box.textContent = text;
		box.hidden = false;
	}

	function reachable(base) {
		var controller = typeof AbortController === "function" ? new AbortController() : null;
		var timer = setTimeout(function () { if (controller) controller.abort(); }, 8000);
		// no-cors: any answer from the server (even a 404) proves it is there; we only need to know it is reachable
		return fetch(base + "/api/method/ping", { mode: "no-cors", cache: "no-store", signal: controller ? controller.signal : undefined })
			.then(function () { return true; }, function () { return false; })
			.then(function (ok) { clearTimeout(timer); return ok; });
	}

	function connect(base) {
		$("connecting-text").textContent = "جارٍ الاتصال بـ " + base.replace(/^https?:\/\//, "");
		show("connecting");
		return reachable(base).then(function (ok) {
			if (!ok) {
				show(cfg.server ? "locked" : "form");
				showError(MESSAGES.unreachable);
				return;
			}
			write(base);
			location.replace(base + (cfg.path || "/"));
		});
	}

	function start() {
		$("title").textContent = cfg.title || "LedgerX";
		document.title = cfg.title || "LedgerX";
		$("mark").innerHTML = MARKS[cfg.flavor] || MARKS.customer;
		var wanted = cfg.server || read();
		var parsed = wanted ? window.ServerUrl.normalizeServer(wanted) : { error: "empty" };
		if (cfg.server) {
			// the owner built this app for one address: nothing to type
			$("retry").addEventListener("click", function () { connect(parsed.base); });
			if (parsed.base) connect(parsed.base);
			else { show("locked"); showError(MESSAGES.invalid); }
			return;
		}
		if (parsed.base) $("server").value = parsed.base;
		var timer = null;
		$("change").addEventListener("click", function () { clearTimeout(timer); show("form"); $("server").focus(); });
		$("form").addEventListener("submit", function (event) {
			event.preventDefault();
			$("error").hidden = true;
			var result = window.ServerUrl.normalizeServer($("server").value);
			if (!result.base) { showError(MESSAGES[result.error] || MESSAGES.invalid); return; }
			connect(result.base);
		});
		if (parsed.base) {
			// a returning person gets a moment to tap "change server", then the app connects by itself
			$("connecting-text").textContent = "جارٍ الاتصال بـ " + parsed.base.replace(/^https?:\/\//, "");
			show("connecting");
			timer = setTimeout(function () { connect(parsed.base); }, 1200);
		} else {
			show("form");
		}
	}

	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
	else start();
})();
