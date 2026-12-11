import * as esbuild from "esbuild";
import { cpSync, mkdirSync, rmSync } from "node:fs";

// Start fresh each time
rmSync("dist", { recursive: true, force: true });
mkdirSync("dist", { recursive: true });

// Content script: runs inside web pages (must be "iife", not a module)
await esbuild.build({
  entryPoints: ["src/content/index.ts"],
  bundle: true,
  format: "iife",
  target: "chrome120",
  outfile: "dist/content.js",
});

// Service worker: runs in the background (Jhanavi's code)
await esbuild.build({
  entryPoints: ["src/background/index.ts"],
  bundle: true,
  format: "esm",
  target: "chrome120",
  outfile: "dist/background.js",
});

// Options page
await esbuild.build({
  entryPoints: ["src/options/index.ts"],
  bundle: true,
  format: "iife",
  target: "chrome120",
  outfile: "dist/options.js",
});

// Copy the non-code files
cpSync("manifest.json", "dist/manifest.json");
cpSync("config", "dist/config", { recursive: true });
cpSync("src/options/options.html", "dist/options.html");

console.log("Build done -> dist/");