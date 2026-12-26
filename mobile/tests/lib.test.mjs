import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { buildAppConfig, buildConfig, parseServer, patchGradle, patchManifest } from "../scripts/lib.mjs";

const flavors = JSON.parse(readFileSync(new URL("../flavors.json", import.meta.url), "utf8"));

test("every app has its own id, page, apk name and icon folder", () => {
	assert.equal(flavors.customer.path, "/laundry");
	assert.equal(flavors.driver.path, "/laundry-staff");
	assert.deepEqual(Object.keys(flavors).sort(), ["customer", "driver", "employee", "fleet", "salesman"]);
	assert.equal(flavors.employee.path, "/my-hr");
	assert.equal(flavors.salesman.path, "/salesman");
	assert.equal(flavors.fleet.path, "/driver");
	for (const field of ["appId", "apkName", "icon", "path"]) {
		const values = Object.values(flavors).map((f) => f[field]);
		assert.equal(new Set(values).size, values.length, `${field} must be unique`);
	}
	for (const f of Object.values(flavors)) assert.match(f.appId, /^[a-z]+(\.[a-z]+)+$/);
});

test("without a server address the app may navigate anywhere and ask for the address", () => {
	const cfg = buildConfig(flavors.customer, parseServer(""));
	assert.deepEqual(cfg.server.allowNavigation, ["*"]);
	assert.equal(cfg.server.cleartext, true);
});

test("a fixed https address locks navigation to that host and turns cleartext off", () => {
	const server = parseServer("https://laundry.example.com/anything");
	const cfg = buildConfig(flavors.driver, server);
	assert.deepEqual(cfg.server.allowNavigation, ["laundry.example.com"]);
	assert.equal(cfg.server.cleartext, false);
	assert.equal(cfg.android.allowMixedContent, false);
	assert.match(buildAppConfig("driver", flavors.driver, server), /"server":"https:\/\/laundry\.example\.com"/);
});

test("a bad SERVER_URL stops the build instead of shipping a broken app", () => {
	assert.throws(() => parseServer("not a url"));
	assert.throws(() => parseServer("ftp://example.com"));
	assert.throws(() => parseServer("https://user:pw@example.com"));
});

const MANIFEST = `<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="x">
    </application>
    <uses-permission android:name="android.permission.INTERNET" />
</manifest>`;

test("the manifest gets the camera permission once and the right cleartext flag", () => {
	const once = patchManifest(MANIFEST, { cleartext: true });
	assert.equal((once.match(/permission\.CAMERA/g) || []).length, 1);
	assert.match(once, /<application android:usesCleartextTraffic="true"/);
	const twice = patchManifest(once, { cleartext: false });
	assert.equal((twice.match(/permission\.CAMERA/g) || []).length, 1);
	assert.equal((twice.match(/usesCleartextTraffic/g) || []).length, 1);
	assert.match(twice, /usesCleartextTraffic="false"/);
});

test("the version is patched, and a changed template is an error not a silent no-op", () => {
	const gradle = 'defaultConfig {\n    versionCode 1\n    versionName "1.0"\n}';
	assert.equal(patchGradle(gradle, { versionCode: 42, versionName: "0.1.42" }), 'defaultConfig {\n    versionCode 42\n    versionName "0.1.42"\n}');
	assert.throws(() => patchGradle("defaultConfig {}", { versionCode: 1, versionName: "1" }));
});

test("only the apps that need the position get the location permissions, and only once", () => {
	assert.ok(flavors.employee.location && flavors.salesman.location && flavors.fleet.location);
	assert.ok(!flavors.customer.location);
	const without = patchManifest(MANIFEST, { cleartext: true });
	assert.doesNotMatch(without, /ACCESS_FINE_LOCATION/);
	const once = patchManifest(MANIFEST, { cleartext: true, location: true });
	const twice = patchManifest(once, { cleartext: true, location: true });
	for (const name of ["ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION", "location.gps"]) {
		assert.equal((twice.match(new RegExp(name, "g")) || []).length, 1, name);
	}
});
