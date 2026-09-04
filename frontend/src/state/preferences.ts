/**
 * Pure UI preferences -- not world data, so this is `localStorage`-backed
 * rather than living in `useDraft`/`useWorld`. `showDescriptions` is the
 * toggle `changes.md` asks for: whether hovering a property's label shows
 * its short description as a popover.
 */
import { create } from "zustand";
import { persist } from "zustand/middleware";

interface Preferences {
  showDescriptions: boolean;
  toggleDescriptions: () => void;
}

export const usePreferences = create<Preferences>()(
  persist(
    (set) => ({
      showDescriptions: true,
      toggleDescriptions: () => set((s) => ({ showDescriptions: !s.showDescriptions })),
    }),
    { name: "shamash:preferences" },
  ),
);
