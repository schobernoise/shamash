import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

export type Theme = "system" | "light" | "dark";

function applyTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
}

interface Preferences {
  showDescriptions: boolean;
  toggleDescriptions: () => void;

  theme: Theme;
  setTheme: (theme: Theme) => void;

  preferredUnits: Record<string, string>;
  setPreferredUnit: (dimension: string, unit: string) => void;
  clearPreferredUnit: (dimension: string) => void;

  rememberUnitChoices: boolean;
  toggleRememberUnitChoices: () => void;
}

export const usePreferences = create<Preferences>()(
  persist(
    (set) => ({
      showDescriptions: true,
      toggleDescriptions: () => set((s) => ({ showDescriptions: !s.showDescriptions })),

      theme: "system",
      setTheme: (theme) => {
        applyTheme(theme);
        set({ theme });
      },

      preferredUnits: {},
      setPreferredUnit: (dimension, unit) =>
        set((s) => ({ preferredUnits: { ...s.preferredUnits, [dimension]: unit } })),
      clearPreferredUnit: (dimension) =>
        set((s) => {
          const next = { ...s.preferredUnits };
          delete next[dimension];
          return { preferredUnits: next };
        }),

      rememberUnitChoices: false,
      toggleRememberUnitChoices: () =>
        set((s) => {
          const next = !s.rememberUnitChoices;
          if (!next) localStorage.removeItem(unitOverridesStorageKey);
          return { rememberUnitChoices: next };
        }),
    }),
    {
      name: "shamash:preferences",
      onRehydrateStorage: () => (state) => {
        if (state) applyTheme(state.theme);
      },
    },
  ),
);

applyTheme(usePreferences.getState().theme);

const unitOverridesStorageKey = "shamash:unit-overrides";

interface UnitOverrides {
  overrides: Record<string, string>;
  setOverride: (key: string, unit: string) => void;
  clearOverride: (key: string) => void;
}

export const useUnitOverrides = create<UnitOverrides>()(
  persist(
    (set) => ({
      overrides: {},
      setOverride: (key, unit) =>
        set((s) => ({ overrides: { ...s.overrides, [key]: unit } })),
      clearOverride: (key) =>
        set((s) => {
          const next = { ...s.overrides };
          delete next[key];
          return { overrides: next };
        }),
    }),
    {
      name: unitOverridesStorageKey,
      storage: createJSONStorage(() => ({
        getItem: (name) => localStorage.getItem(name),
        setItem: (name, value) => {
          if (usePreferences.getState().rememberUnitChoices) {
            localStorage.setItem(name, value);
          }
        },
        removeItem: (name) => localStorage.removeItem(name),
      })),
    },
  ),
);
