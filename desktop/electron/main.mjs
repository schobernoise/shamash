import { app, BrowserWindow, Menu, clipboard, dialog, ipcMain, session, shell } from "electron";
import { spawn } from "node:child_process";
import { cpSync, createWriteStream, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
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
const STARTUP_TIMEOUT_MS = 60_000;
const WORLD_FILE = "world.yml";
const RECENT_LIMIT = 10;
const TITLE_BAR_HEIGHT = 32;
const MIN_WIDTH = 360;
const MIN_HEIGHT = 1;
const LOG_TAIL_LINES = 20;

let server = null;
let quitting = false;
let window = null;
let url = null;
let openFolderPath = null;
let serverLog = null;
let logTail = [];

function logPath() {
  return path.join(app.getPath("logs"), "server.log");
}

function record(chunk) {
  serverLog.write(chunk);
  logTail = logTail.concat(chunk.toString("utf-8").split(/\r?\n/).filter(Boolean)).slice(-LOG_TAIL_LINES);
}

async function fail(message) {
  quitting = true;
  server?.kill();
  if (serverLog) await new Promise((resolve) => serverLog.end(resolve));
  const detail = logTail.length ? `Last lines of ${logPath()}:\n\n${logTail.join("\n")}` : "";
  const buttons = serverLog ? ["Quit", "Copy log", "Save log…"] : ["Quit"];
  for (;;) {
    const choice = dialog.showMessageBoxSync({ type: "error", title: "shamash-desktop", message, detail, buttons, defaultId: 0, cancelId: 0, noLink: true });
    if (choice === 0) break;
    if (choice === 1) clipboard.writeText(readFileSync(logPath(), "utf-8"));
    if (choice === 2) {
      const target = dialog.showSaveDialogSync({ defaultPath: path.join(app.getPath("desktop"), "shamash-server.log") });
      if (target) writeFileSync(target, readFileSync(logPath()));
    }
  }
  app.exit(1);
}

function listenable(port) {
  return new Promise((resolve) => {
    const probe = createServer();
    probe.once("error", () => resolve(null));
    probe.listen(port, "127.0.0.1", () => {
      const { port: bound } = probe.address();
      probe.close(() => resolve(bound));
    });
  });
}

function portPath() {
  return path.join(app.getPath("userData"), "port");
}

async function stablePort() {
  const remembered = existsSync(portPath()) ? Number(readFileSync(portPath(), "utf-8")) : 0;
  const port = (remembered && (await listenable(remembered))) || (await listenable(0));
  if (!port) throw new Error("no free port on 127.0.0.1");
  if (port !== remembered) writeFileSync(portPath(), String(port), "utf-8");
  return port;
}

function startServer(port, project) {
  const workspace = app.getPath("userData");
  mkdirSync(workspace, { recursive: true });
  const env = { ...process.env, SHAMASH_WEB_ROOT: WEB_ROOT };
  delete env.SHAMASH_PROJECT;
  if (project) env.SHAMASH_PROJECT = project;
  openFolderPath = project ? path.resolve(project) : null;
  if (!serverLog) {
    mkdirSync(path.dirname(logPath()), { recursive: true });
    serverLog = createWriteStream(logPath(), { flags: "w" });
  }
  serverLog.write(`--- ${new Date().toISOString()} ${SERVER_BIN} port ${port} project ${project ?? "none"}\n`);
  server = spawn(SERVER_BIN, ["--host", "127.0.0.1", "--port", String(port)], {
    cwd: workspace,
    env: { ...env, PYTHONUNBUFFERED: "1" },
    stdio: ["ignore", "pipe", "pipe"],
  });
  for (const [from, to] of [[server.stdout, process.stdout], [server.stderr, process.stderr]]) {
    from.on("data", (chunk) => {
      if (!app.isPackaged) to.write(chunk);
      record(chunk);
    });
  }
  server.once("error", (error) => fail(`cannot start ${SERVER_BIN}: ${error.message}`));
  server.once("close", (code, signal) => {
    if (!quitting) fail(`shamash-server exited (code ${code}, signal ${signal})`);
  });
}

function stopServer() {
  const stopping = server;
  server = null;
  stopping.removeAllListeners("close");
  return new Promise((resolve) => {
    stopping.once("close", resolve);
    stopping.kill();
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

function recentPath() {
  return path.join(app.getPath("userData"), "recent.json");
}

function readRecent() {
  const file = recentPath();
  if (!existsSync(file)) return [];
  return JSON.parse(readFileSync(file, "utf-8")).filter((folder) => existsSync(path.join(folder, WORLD_FILE)));
}

function remember(folder) {
  const recent = [folder, ...readRecent().filter((known) => known !== folder)].slice(0, RECENT_LIMIT);
  writeFileSync(recentPath(), JSON.stringify(recent, null, 2), "utf-8");
}

function refuse(message, detail) {
  dialog.showMessageBoxSync(window, { type: "warning", message, detail });
  return false;
}

async function switchTo(folder) {
  await stopServer();
  startServer(new URL(url).port, folder);
  await waitForHealth(url);
  if (folder) remember(folder);
  window.webContents.reload();
  return true;
}

async function openProject() {
  const chosen = await dialog.showOpenDialog(window, { title: "open project", properties: ["openDirectory"] });
  if (chosen.canceled) return false;
  return openFolder(chosen.filePaths[0]);
}

function openFolder(folder) {
  if (!existsSync(path.join(folder, WORLD_FILE))) {
    return refuse(`${folder} is not a project`, `A project folder holds its world as ${WORLD_FILE}.`);
  }
  return switchTo(folder);
}

async function newProject() {
  const chosen = await dialog.showSaveDialog(window, {
    title: "new project",
    buttonLabel: "create",
    defaultPath: path.join(app.getPath("documents"), "world"),
    properties: ["createDirectory", "showOverwriteConfirmation"],
  });
  if (chosen.canceled) return false;
  const folder = chosen.filePath;
  if (existsSync(folder) && readdirSync(folder).length) {
    return refuse(`${folder} is not empty`, "A new project starts in an empty folder.");
  }
  mkdirSync(folder, { recursive: true });
  return switchTo(folder);
}

async function openInProject(relative) {
  if (!openFolderPath) return "no project is open";
  const target = path.resolve(openFolderPath, relative);
  if (target !== openFolderPath && !target.startsWith(openFolderPath + path.sep)) return `${relative} is outside the project`;
  if (!existsSync(target)) return `${relative} does not exist yet`;
  return shell.openPath(target);
}

async function exportFromProject(relative) {
  if (!openFolderPath) return { error: "no project is open" };
  const source = path.resolve(openFolderPath, relative);
  if (!source.startsWith(openFolderPath + path.sep) || !existsSync(source)) return { error: `${relative} is not an export of this project` };
  const choice = await dialog.showOpenDialog(window, { title: "Export to", properties: ["openDirectory", "createDirectory"] });
  if (choice.canceled || !choice.filePaths.length) return { path: null };
  const target = path.join(choice.filePaths[0], path.basename(source));
  if (existsSync(target)) return { error: `${target} already exists` };
  cpSync(source, target, { recursive: true });
  return { path: target };
}

async function savePagePdf(contents, name) {
  const { canceled, filePath } = await dialog.showSaveDialog(window, { defaultPath: name, filters: [{ name: "PDF", extensions: ["pdf"] }] });
  if (canceled || !filePath) return null;
  writeFileSync(filePath, await contents.printToPDF({ landscape: true, printBackground: true }));
  return filePath;
}

function useBridge() {
  ipcMain.handle("project:open", openProject);
  ipcMain.handle("project:new", newProject);
  ipcMain.handle("project:recent", readRecent);
  ipcMain.handle("project:open-recent", (_event, folder) => openFolder(folder));
  ipcMain.handle("project:close", () => switchTo(null));
  ipcMain.handle("project:open-path", (_event, relative) => openInProject(String(relative)));
  ipcMain.handle("project:export", (_event, relative) => exportFromProject(String(relative)));
  ipcMain.handle("page:pdf", (event, name) => savePagePdf(event.sender, String(name)));
  ipcMain.on("title-bar", (_event, color, symbolColor) =>
    window.setTitleBarOverlay({ color, symbolColor, height: TITLE_BAR_HEIGHT }),
  );
}

function askBeforeDiscarding(event) {
  const choice = dialog.showMessageBoxSync(window, {
    type: "question",
    buttons: ["keep editing", "discard"],
    defaultId: 0,
    cancelId: 0,
    message: `${WORLD_FILE} has unsaved changes`,
    detail: "Discard them?",
  });
  if (choice === 1) event.preventDefault();
}

async function open() {
  useKeyMenu();
  useBridge();
  await session.defaultSession.clearCache();
  const port = await stablePort();
  url = `http://127.0.0.1:${port}`;
  startServer(port, process.env.SHAMASH_PROJECT ?? null);
  await waitForHealth(url);
  window = new BrowserWindow({
    show: false,
    minWidth: MIN_WIDTH,
    minHeight: MIN_HEIGHT,
    titleBarStyle: "hidden",
    titleBarOverlay: { color: "#000000", symbolColor: "#f2c318", height: TITLE_BAR_HEIGHT },
    backgroundColor: "#000000",
    webPreferences: { sandbox: true, preload: path.join(HERE, "preload.cjs") },
  });
  window.webContents.on("will-prevent-unload", askBeforeDiscarding);
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  window.maximize();
  window.show();
  await window.loadURL(url);
}

app.on("will-quit", () => {
  quitting = true;
  server?.kill();
});
app.on("window-all-closed", () => app.quit());
app.whenReady().then(open).catch((error) => fail(error.message));
