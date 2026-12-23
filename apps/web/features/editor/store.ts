import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

export type OptimizationMode = "text" | "prompt";
export type OptimizationLevel = "conservative" | "balanced" | "aggressive";

interface EditorState {
  mode: OptimizationMode;
  level: OptimizationLevel;
  modelId: string;
  /** Held in memory only; never written to browser storage. */
  original: string;
  setMode: (mode: OptimizationMode) => void;
  setLevel: (level: OptimizationLevel) => void;
  setModelId: (id: string) => void;
  setOriginal: (text: string) => void;
  clear: () => void;
}

export const DEFAULT_MODEL = "gpt-4o";

export const useEditor = create<EditorState>()(
  persist(
    (set) => ({
      mode: "text",
      level: "balanced",
      modelId: DEFAULT_MODEL,
      original: "",
      setMode: (mode) => set({ mode }),
      setLevel: (level) => set({ level }),
      setModelId: (modelId) => set({ modelId }),
      setOriginal: (original) => set({ original }),
      clear: () => set({ original: "" }),
    }),
    {
      name: "compresso-editor-prefs",
      storage: createJSONStorage(() => localStorage),
      // Preferences only. The text itself is never persisted.
      partialize: (s) => ({ level: s.level, modelId: s.modelId }),
    },
  ),
);

export const MODE_OPTIONS = [
  { value: "text", label: "Text", description: "Human-readable content" },
  { value: "prompt", label: "Prompt", description: "Instructions sent to an LLM" },
] as const;

export const LEVEL_OPTIONS = [
  { value: "conservative", label: "Conservative", description: "Minimal, high-confidence substitutions" },
  { value: "balanced", label: "Balanced", description: "Phrase replacement and concise rewrites" },
  { value: "aggressive", label: "Aggressive", description: "Sentence and paragraph restructuring" },
] as const;

export const MAX_INPUT_CHARS = 100_000;
