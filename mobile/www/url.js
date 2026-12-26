// Turns whatever the person typed into the server's origin (pure; also loaded by the Node tests).
(function (root, factory) {
	if (typeof module === "object" && module.exports) module.exports = factory();
	else root.ServerUrl = factory();
})(typeof self !== "undefined" ? self : this, function () {
	var LOCAL = /^(localhost|\d{1,3}(\.\d{1,3}){3}|.*\.local|.*\.localhost)$/i;

	function normalizeServer(input) {
		var text = String(input == null ? "" : input).replace(/\s+/g, "");
		if (!text) return { error: "empty" };
		if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(text)) {
			var host = text.split(/[\/?#]/)[0].replace(/:\d+$/, "");
			text = (LOCAL.test(host) ? "http://" : "https://") + text; // a name on the internet is https, a machine on the network is http
		}
		var url;
		try {
			url = new URL(text);
		} catch (e) {
			return { error: "invalid" };
		}
		if (url.protocol !== "https:" && url.protocol !== "http:") return { error: "scheme" };
		if (url.username || url.password) return { error: "invalid" };
		if (!url.hostname) return { error: "invalid" };
		return { base: url.origin }; // path, query and hash are dropped: the app opens its own page
	}

	return { normalizeServer: normalizeServer };
});
