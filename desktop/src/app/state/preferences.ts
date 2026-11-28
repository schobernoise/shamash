const LAST_PHI = "shamash-desktop.last-phi";
const LAST_LENS = "shamash-desktop.last-lens";
const SHADOWS = "shamash-desktop.shadows";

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

export const lastPhiRoute = () => read(LAST_PHI);
export const rememberPhiRoute = (route: string) => write(LAST_PHI, route);
export const lastLens = () => read(LAST_LENS);
export const rememberLens = (lens: string) => write(LAST_LENS, lens);
export const shadowsOn = () => read(SHADOWS) !== "off";

export function applyShadows(on: boolean): void {
  write(SHADOWS, on ? "on" : "off");
  document.documentElement.classList.toggle("flat", !on);
}
