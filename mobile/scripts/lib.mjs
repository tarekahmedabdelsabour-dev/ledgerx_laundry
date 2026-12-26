// Pure helpers for building the two Android apps (no file access here, so the tests can run them anywhere).

export function parseServer(value) {
	const text = String(value || "").trim();
	if (!text) return null;
	let url;
	try {
		url = new URL(text);
	} catch {
		throw new Error(`SERVER_URL is not a valid address: ${text}`);
	}
	if (!["https:", "http:"].includes(url.protocol) || url.username || url.password) {
		throw new Error(`SERVER_URL must be a plain http(s) address: ${text}`);
	}
	return url;
}

/** capacitor.config.json for one flavor. A fixed https server locks navigation to that host. */
export function buildConfig(flavor, server) {
	const locked = server && server.protocol === "https:";
	return {
		appId: flavor.appId,
		appName: flavor.appName,
		webDir: "www",
		server: {
			androidScheme: "https",
			cleartext: !locked,
			allowNavigation: server ? [server.host] : ["*"],
		},
		android: { allowMixedContent: !locked },
	};
}

/** www/config.js: what the connect screen needs to know. */
export function buildAppConfig(key, flavor, server) {
	return `window.APP_CONFIG = ${JSON.stringify({
		flavor: key,
		title: flavor.appName,
		path: flavor.path,
		server: server ? server.origin : "",
	})};\n`;
}

export function patchManifest(xml, { cleartext, location = false }) {
	let out = xml;
	const add = (tag) => {
		if (!out.includes(tag.match(/android:name="([^"]+)"/)[1])) out = out.replace("</manifest>", `    ${tag}\n</manifest>`);
	};
	add('<uses-permission android:name="android.permission.CAMERA" />');
	add('<uses-feature android:name="android.hardware.camera" android:required="false" />');
	add('<uses-feature android:name="android.hardware.camera.autofocus" android:required="false" />');
	if (location) {
		add('<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />');
		add('<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />');
		add('<uses-feature android:name="android.hardware.location.gps" android:required="false" />');
	}
	out = out.replace(/\s+android:usesCleartextTraffic="[^"]*"/, "");
	out = out.replace("<application", `<application android:usesCleartextTraffic="${cleartext ? "true" : "false"}"`);
	return out;
}

export function patchGradle(text, { versionCode, versionName }) {
	if (!/versionCode\s+\d+/.test(text) || !/versionName\s+"[^"]*"/.test(text)) {
		throw new Error("build.gradle has no versionCode/versionName to patch: the Capacitor template changed");
	}
	return text
		.replace(/versionCode\s+\d+/, `versionCode ${Number(versionCode)}`)
		.replace(/versionName\s+"[^"]*"/, `versionName "${versionName}"`);
}
