#!/usr/bin/env node
/**
 * 将 ../erp-property-mcp/src 同步到 vendor/src，供 npm pack / publish 使用。
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const pkgRoot = path.resolve(__dirname, "..");
const srcDir = path.resolve(pkgRoot, "..", "erp-property-mcp", "src");
const destDir = path.join(pkgRoot, "vendor", "src");

function copyDir(from, to) {
  fs.mkdirSync(to, { recursive: true });
  for (const entry of fs.readdirSync(from, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name.endsWith(".pyc")) {
      continue;
    }
    const source = path.join(from, entry.name);
    const target = path.join(to, entry.name);
    if (entry.isDirectory()) {
      copyDir(source, target);
    } else {
      fs.copyFileSync(source, target);
    }
  }
}

if (!fs.existsSync(path.join(srcDir, "erp_property_mcp"))) {
  console.error(`[sync-vendor] 找不到源码目录: ${srcDir}`);
  process.exit(1);
}

fs.rmSync(path.join(pkgRoot, "vendor"), { recursive: true, force: true });
copyDir(srcDir, destDir);
console.log(`[sync-vendor] synced ${srcDir} -> ${destDir}`);
