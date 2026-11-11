import { app, BrowserWindow, Menu, dialog } from "electron";
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { createServer } from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const EXE = process.platform === "win32" ? ".exe" : "";
const WEB_ROOT = app.isPackaged ? path.join(process.resourcesPath, "web") : path.resolve(HERE, "../dist/browser");
const BUNDLED_BIN = app.isPackaged
  ? path.join(process.resourcesPath, "server", `shamash-server${EXE}`)
  : path.resolve(HERE, "../../server/venv", process.platform === "win32" ? "Scripts" : "bin", `shamash-server${EXE}`);
const SERVER_BIN = process.env.SHAMASH_SERVER_BIN ?? BUNDLED_BIN;
const STARTUP_TIMEOUT_MS = 15_000;

let server = null;
let quitting = false;

function fail(message) {
  quitting = true;
  server?.kill();
  dialog.showErrorBox("shamash-desktop", message);
  app.exit(1);
}

function freePort() {
  return new Promise((resolve, reject) => {
    const probe = createServer();
    probe.once("error", reject);
    probe.listen(0, "127.0.0.1", () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

function startServer(port) {
  const workspace = app.getPath("userData");
  mkdirSync(workspace, { recursive: true });
  server = spawn(SERVER_BIN, ["--host", "127.0.0.1", "--port", String(port)], {
    cwd: workspace,
    env: { ...process.env, SHAMASH_WEB_ROOT: WEB_ROOT },
    stdio: "inherit",
  });
  server.once("error", (error) => fail(`cannot start ${SERVER_BIN}: ${error.message}`));
  server.once("exit", (code, signal) => {
    if (!quitting) fail(`shamash-server exited (code ${code}, signal ${signal})`);
  });
}

async function waitForHealth(url) {
  const deadline = Date.now() + STARTUP_TIMEOUT_MS;
  while (Date.now() < deadline) {
    const response = await fetch(`${url}/healthz`).catch(() => null);
    if (response?.ok) return;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`shamash-server did not answer ${url}/healthz within ${STARTUP_TIMEOUT_MS / 1000} s`);
}

function useKeyMenu() {
  Menu.setApplicationMenu(
    Menu.buildFromTemplate([
      {
        label: "shamash",
        submenu: [
          { role: "quit", accelerator: "CmdOrCtrl+Q" },
          { role: "togglefullscreen", accelerator: "F11" },
          { role: "reload", accelerator: "CmdOrCtrl+R" },
          { role: "toggleDevTools", accelerator: "CmdOrCtrl+Shift+I" },
        ],
      },
    ]),
  );
}

async function open() {
  useKeyMenu();
  const port = await freePort();
  const url = `http://127.0.0.1:${port}`;
  startServer(port);
  await waitForHealth(url);
  const window = new BrowserWindow({
    fullscreen: true,
    frame: false,
    backgroundColor: "#000000",
    webPreferences: { sandbox: true },
  });
  await window.loadURL(url);
}

app.on("before-quit", () => {
  quitting = true;
  server?.kill();
});
app.on("window-all-closed", () => app.quit());
app.whenReady().then(open).catch((error) => fail(error.message));
