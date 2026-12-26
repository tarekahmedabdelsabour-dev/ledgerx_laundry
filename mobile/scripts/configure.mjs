// node scripts/configure.mjs <customer|driver>   (env: SERVER_URL optional)
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { buildAppConfig, buildConfig, parseServer } from "./lib.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const key = process.argv[2];
const flavors = JSON.parse(readFileSync(join(root, "flavors.json"), "utf8"));
if (!flavors[key]) {
	console.error(`usage: configure.mjs <${Object.keys(flavors).join("|")}>`);
	process.exit(1);
}
const server = parseServer(process.env.SERVER_URL);
writeFileSync(join(root, "capacitor.config.json"), JSON.stringify(buildConfig(flavors[key], server), null, 2) + "\n");
writeFileSync(join(root, "www", "config.js"), buildAppConfig(key, flavors[key], server));
console.log(`configured ${key} (${flavors[key].appId})${server ? ` for ${server.origin}` : " with the connect screen"}`);
