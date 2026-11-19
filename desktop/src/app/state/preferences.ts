const START_WITH_SAMPLE = "shamash-desktop.start-with-sample";
const LAST_PHI = "shamash-desktop.last-phi";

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

export const startWithSample = () => read(START_WITH_SAMPLE) !== "off";
export const setStartWithSample = (on: boolean) => write(START_WITH_SAMPLE, on ? "on" : "off");
export const lastPhiRoute = () => read(LAST_PHI);
export const rememberPhiRoute = (route: string) => write(LAST_PHI, route);
