const LAST_LENS = "shamash-desktop.last-lens";
const SHADOWS = "shamash-desktop.shadows";
const VERBOSE = "shamash-desktop.verbose-log";
const NOTIFY = "shamash-desktop.system-notifications";
const UPDATE_CHECK = "shamash-desktop.update-check";
const FOLLOWS_MEAN = "shamash-desktop.follows-mean";
const LOG_FILTER = "shamash-desktop.log-filter";

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    return;
  }
}

export const lastLens = () => read(LAST_LENS);
export const rememberLens = (lens: string) => write(LAST_LENS, lens);
export const shadowsOn = () => read(SHADOWS) !== "off";

export function applyShadows(on: boolean): void {
  write(SHADOWS, on ? "on" : "off");
  document.documentElement.classList.toggle("flat", !on);
}

export const followsMean = () => read(FOLLOWS_MEAN);
export const rememberFollowsMean = (field: string) => write(FOLLOWS_MEAN, field);

export type LogFilter = "all" | "warnings" | "errors";
export const verboseLog = () => read(VERBOSE) === "on";
export const setVerboseLog = (on: boolean) => write(VERBOSE, on ? "on" : "off");
export const systemNotifications = () => read(NOTIFY) === "on";
export const setSystemNotifications = (on: boolean) => write(NOTIFY, on ? "on" : "off");
export const updateCheck = () => read(UPDATE_CHECK) !== "off";
export const setUpdateCheck = (on: boolean) => write(UPDATE_CHECK, on ? "on" : "off");
export const logFilter = (): LogFilter => (["warnings", "errors"].includes(read(LOG_FILTER) ?? "") ? (read(LOG_FILTER) as LogFilter) : "all");
export const setLogFilter = (filter: LogFilter) => write(LOG_FILTER, filter);
