#!/usr/bin/env node
/**
 * stdio 启动器：通过 npx 启动鼎尖 ERP 房源 MCP（底层为 Python）。
 * 首次运行会在用户缓存目录创建 venv 并安装依赖。
 */
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PKG_ROOT = path.resolve(__dirname, "..");
const CACHE_ROOT = path.join(os.homedir(), ".cache", "dingjian-erp-property-mcp");
const VENV_DIR = path.join(CACHE_ROOT, "venv");
const MARKER = path.join(CACHE_ROOT, "installed-1.0.0");

function fail(message) {
  console.error(`[dingjian-erp-property-mcp] ${message}`);
  process.exit(1);
}

function resolvePython() {
  const candidates = process.platform === "win32"
    ? ["py", "python", "python3"]
    : ["python3", "python"];
  for (const cmd of candidates) {
    const probe = spawnSync(cmd, ["-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"], {
      encoding: "utf8",
    });
    if (probe.status === 0) {
      return cmd;
    }
  }
  return null;
}

function resolveVendorSrc() {
  const bundled = path.join(PKG_ROOT, "vendor", "src");
  if (fs.existsSync(path.join(bundled, "erp_property_mcp"))) {
    return bundled;
  }
  // 本地开发：mcp/npx-package → mcp/erp-property-mcp/src
  const sibling = path.resolve(PKG_ROOT, "..", "erp-property-mcp", "src");
  if (fs.existsSync(path.join(sibling, "erp_property_mcp"))) {
    return sibling;
  }
  return null;
}

function venvPython() {
  if (process.platform === "win32") {
    return path.join(VENV_DIR, "Scripts", "python.exe");
  }
  return path.join(VENV_DIR, "bin", "python");
}

function run(cmd, args, opts = {}) {
  const result = spawnSync(cmd, args, {
    encoding: "utf8",
    stdio: opts.stdio ?? "inherit",
    env: opts.env ?? process.env,
  });
  if (result.status !== 0) {
    fail(`命令失败: ${cmd} ${args.join(" ")}`);
  }
}

function ensureVenv(pythonCmd, vendorSrc) {
  fs.mkdirSync(CACHE_ROOT, { recursive: true });
  const py = venvPython();
  if (!fs.existsSync(MARKER) || !fs.existsSync(py)) {
    if (fs.existsSync(VENV_DIR)) {
      fs.rmSync(VENV_DIR, { recursive: true, force: true });
    }
    run(pythonCmd, ["-m", "venv", VENV_DIR]);
    const req = path.join(PKG_ROOT, "requirements.txt");
    run(py, ["-m", "pip", "install", "--upgrade", "pip"]);
    run(py, ["-m", "pip", "install", "-r", req]);
    fs.writeFileSync(MARKER, `${new Date().toISOString()}\nvendor=${vendorSrc}\n`, "utf8");
  }
}

function main() {
  const pythonCmd = resolvePython();
  if (!pythonCmd) {
    fail(
      "未找到 Python 3.10+。WorkBuddy/本机需安装 Python 后重试。\n" +
        "macOS: brew install python@3.12\n" +
        "说明: 本 MCP 核心为 Python，npx 仅负责启动包装。",
    );
  }

  const vendorSrc = resolveVendorSrc();
  if (!vendorSrc) {
    fail("未找到 Python 包源码（vendor/src 或 ../erp-property-mcp/src）。请先执行 npm run sync-vendor。");
  }

  ensureVenv(pythonCmd, vendorSrc);

  const env = {
    ...process.env,
    PYTHONPATH: [vendorSrc, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter),
    PYTHONUNBUFFERED: "1",
  };

  const child = spawn(venvPython(), ["-m", "erp_property_mcp"], {
    stdio: "inherit",
    env,
  });

  const forward = (signal) => {
    if (!child.killed) {
      child.kill(signal);
    }
  };
  process.on("SIGINT", () => forward("SIGINT"));
  process.on("SIGTERM", () => forward("SIGTERM"));

  child.on("exit", (code, signal) => {
    if (signal) {
      process.exit(1);
    }
    process.exit(code ?? 1);
  });
}

main();
