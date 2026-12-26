// node scripts/patch-android.mjs <flavor key from flavors.json>   (after `npx cap add android`; env: SERVER_URL, VERSION_CODE, VERSION_NAME)
import { cpSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { buildConfig, parseServer, patchGradle, patchManifest } from "./lib.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const key = process.argv[2];
const flavors = JSON.parse(readFileSync(join(root, "flavors.json"), "utf8"));
const flavor = flavors[key];
if (!flavor) {
	console.error("unknown flavor");
	process.exit(1);
}
const server = parseServer(process.env.SERVER_URL);
const app = join(root, "android", "app");

const manifestPath = join(app, "src", "main", "AndroidManifest.xml");
const cleartext = buildConfig(flavor, server).server.cleartext;
writeFileSync(manifestPath, patchManifest(readFileSync(manifestPath, "utf8"), { cleartext, location: Boolean(flavor.location) }));

const gradlePath = join(app, "build.gradle");
writeFileSync(gradlePath, patchGradle(readFileSync(gradlePath, "utf8"), {
	versionCode: process.env.VERSION_CODE || "1",
	versionName: process.env.VERSION_NAME || "0.1.0",
}));

// one plain PNG icon per density; the template's adaptive icon would win over it on Android 8+, so it goes
const res = join(app, "src", "main", "res");
rmSync(join(res, "mipmap-anydpi-v26"), { recursive: true, force: true });
const icons = join(root, "resources", flavor.icon);
for (const density of readdirSync(icons)) cpSync(join(icons, density), join(res, density), { recursive: true });
for (const name of ["ic_launcher_foreground.png", "ic_launcher_background.png"]) {
	for (const density of readdirSync(res).filter((d) => d.startsWith("mipmap-"))) rmSync(join(res, density, name), { force: true });
}
console.log(`patched android project for ${key}; manifest cleartext=${cleartext}; icons from ${existsSync(icons) ? icons : "?"}`);
