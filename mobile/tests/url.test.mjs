import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

// www/url.js is a plain browser script (this package is "type": "module"), so run it the way a browser does
const sandbox = { self: {}, URL };
vm.runInNewContext(readFileSync(new URL("../www/url.js", import.meta.url), "utf8"), sandbox);
const { normalizeServer } = sandbox.self.ServerUrl;

test("a name on the internet gets https, a machine on the network gets http", () => {
	assert.equal(normalizeServer("laundry.example.com").base, "https://laundry.example.com");
	assert.equal(normalizeServer("192.168.1.20:8000").base, "http://192.168.1.20:8000");
	assert.equal(normalizeServer("localhost:8000").base, "http://localhost:8000");
	assert.equal(normalizeServer("pc.local").base, "http://pc.local");
});

test("only the origin is kept: the app opens its own page", () => {
	assert.equal(normalizeServer("https://Laundry.Example.com/laundry?x=1#top").base, "https://laundry.example.com");
	assert.equal(normalizeServer("  https://a.trycloudflare.com/  ").base, "https://a.trycloudflare.com");
	assert.equal(normalizeServer("https://a.example.com:8443/x").base, "https://a.example.com:8443");
});

test("nothing odd is accepted", () => {
	assert.equal(normalizeServer("").error, "empty");
	assert.equal(normalizeServer("   ").error, "empty");
	assert.equal(normalizeServer(null).error, "empty");
	assert.equal(normalizeServer("javascript://x/%0aalert(1)").error, "scheme");
	assert.equal(normalizeServer("file:///etc/passwd").error, "scheme");
	assert.equal(normalizeServer("ftp://example.com").error, "scheme");
	assert.equal(normalizeServer("https://user:pass@example.com").error, "invalid");
	assert.equal(normalizeServer("https://").error, "invalid");
});
