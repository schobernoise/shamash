/**
 * Pure UI preferences -- not world data, so this is `localStorage`-backed
 * rather than living in `useDraft`/`useWorld`. `showDescriptions` is the
 * toggle `changes.md` asks for: whether hovering a property's label shows
 * its short description as a popover.
 *
 * `theme` and `preferredUnits` are the other two: `theme` drives the
 * `[data-theme]` attribute `styles/global.css` keys its light/dark palette
 * off (see the block above `.themebtn`), applied here rather than in a
 * component so it takes effect before anything renders and stays in sync
 * with no component needing to mount. `preferredUnits` is a dimension ->
 * unit map (e.g. `{ mass: "MEarth" }`) that `values.tsx`/`MatrixTable.tsx`
 * read to re-express every Quantity of that dimension, project-wide -- see
 * `lib/units.ts` for the conversion itself.
 */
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

  /** dimension -> preferred display unit, applied everywhere unless a
   *  per-value quick-switch (see `useUnitOverrides` below) overrides it. */
  preferredUnits: Record<string, string>;
  setPreferredUnit: (dimension: string, unit: string) => void;
  clearPreferredUnit: (dimension: string) => void;

  /** Whether the per-value quick-switch dropdown (`UnitCell` in
   *  `values.tsx`) survives a reload. Off by default: those picks are meant
   *  to be a scratch "let me see this in km for a second", not a second
   *  place unit choices live. */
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
          // Turning "remember" off doesn't just stop future writes -- it
          // clears whatever was already written, so the flag's own state
          // stays honest about what's on disk.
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

// Apply immediately too: zustand's `persist` hydrates localStorage
// synchronously in the browser, so by the time this module finishes
// evaluating the theme is already the persisted one -- `onRehydrateStorage`
// above is the belt-and-braces case (e.g. a slower/async storage backend).
applyTheme(usePreferences.getState().theme);

const unitOverridesStorageKey = "shamash:unit-overrides";

interface UnitOverrides {
  /** `${type}:${id}:${propertyName}` -> a display unit that overrides both
   *  the server's resolved unit and `preferredUnits` for just this one
   *  value. Session-only unless `rememberUnitChoices` is on. */
  overrides: Record<string, string>;
  setOverride: (key: string, unit: string) => void;
  clearOverride: (key: string) => void;
}

/** Persisted through the same `localStorage` mechanism as `usePreferences`,
 *  but the storage adapter only actually writes when `rememberUnitChoices`
 *  is on -- so with the flag off the store still works normally within the
 *  tab (a picked unit sticks while you navigate) but leaves nothing behind
 *  on reload, which is what "session-only" means for a page with no server
 *  session of its own. */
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
