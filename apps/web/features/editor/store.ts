import { create } from "zustand";

export type OptimizationMode = "text" | "prompt";
export type OptimizationLevel = "conservative" | "balanced" | "aggressive";

interface EditorState {
  mode: OptimizationMode;
  level: OptimizationLevel;
  /** Held in memory only. Nothing is persisted until saved history exists (Phase 3). */
  original: string;
  setMode: (mode: OptimizationMode) => void;
  setLevel: (level: OptimizationLevel) => void;
  setOriginal: (text: string) => void;
  clear: () => void;
}

export const useEditor = create<EditorState>((set) => ({
  mode: "text",
  level: "balanced",
  original: "",
  setMode: (mode) => set({ mode }),
  setLevel: (level) => set({ level }),
  setOriginal: (original) => set({ original }),
  clear: () => set({ original: "" }),
}));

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
