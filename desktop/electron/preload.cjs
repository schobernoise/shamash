const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("shamashDesktop", {
  openProject: () => ipcRenderer.invoke("project:open"),
  newProject: () => ipcRenderer.invoke("project:new"),
  recentProjects: () => ipcRenderer.invoke("project:recent"),
  openRecent: (folder) => ipcRenderer.invoke("project:open-recent", folder),
  closeProject: () => ipcRenderer.invoke("project:close"),
  openInProject: (relative) => ipcRenderer.invoke("project:open-path", relative),
  exportFromProject: (relative) => ipcRenderer.invoke("project:export", relative),
  savePdf: (name) => ipcRenderer.invoke("page:pdf", name),
  setTitleBar: (color, symbolColor) => ipcRenderer.send("title-bar", color, symbolColor),
});
