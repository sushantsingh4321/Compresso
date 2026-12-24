"use client";

import type { EditOut } from "@compresso/shared-contracts";

import type { OptimizationMode } from "@/features/editor/store";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";

import { useSendFeedback } from "./api";

type Level = "conservative" | "balanced" | "aggressive";

/** Ask whether the optimized text kept the meaning, and which edits did not. */
export function RateResult({
  original,
  optimized,
  edits,
  mode,
  level,
  modelId,
}: {
  original: string;
  optimized: string;
  /** Edits applied to `optimized`. */
  edits: EditOut[];
  mode: OptimizationMode;
  level: Level;
  modelId: string;
}) {
  const send = useSendFeedback();
  const [meaning, setMeaning] = useState<"kept" | "changed" | null>(null);
  const [flagged, setFlagged] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [includeTexts, setIncludeTexts] = useState(false);

  if (send.isSuccess) {
    return (
      <p className="text-[13px] text-fg-muted" role="status">
        Thanks: your rating helps us measure how often edits keep the meaning.
      </p>
    );
  }

  function submit(choice: "kept" | "changed") {
    const rules = edits.filter((e) => flagged.includes(e.id)).map((e) => e.rule_id ?? `${e.source}.${e.category}`);
    send.mutate({
      kind: "result",
      meaning: choice,
      message: choice === "changed" ? message : "",
      rule_ids: choice === "changed" ? rules : [],
      mode,
      level,
      model_id: modelId,
      original_text: includeTexts ? original : null,
      optimized_text: includeTexts ? optimized : null,
    });
  }

  return (
    <section aria-labelledby="rate-title" className="rounded-md border border-border p-4">
      <h3 id="rate-title" className="text-[13px] font-medium">
        Did this keep the meaning?
      </h3>
      <div className="mt-2 flex gap-2">
        <Button size="sm" loading={send.isPending && meaning === "kept"} onClick={() => { setMeaning("kept"); submit("kept"); }}>
          Yes, same meaning
        </Button>
        <Button size="sm" variant={meaning === "changed" ? "danger" : "secondary"} aria-pressed={meaning === "changed"} onClick={() => setMeaning("changed")}>
          No, meaning changed
        </Button>
      </div>
      {meaning === "changed" ? (
        <form
          className="mt-3 flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            submit("changed");
          }}
        >
          {edits.length ? (
            <fieldset>
              <legend className="text-[12px] text-fg-muted">Which edits changed it? (optional)</legend>
              <ul className="mt-1.5 flex max-h-48 flex-col gap-1 overflow-auto">
                {edits.map((e) => (
                  <li key={e.id}>
                    <label className="flex items-start gap-2 text-[13px]">
                      <input
                        type="checkbox"
                        className="mt-0.5 accent-[var(--accent)]"
                        checked={flagged.includes(e.id)}
                        onChange={(ev) =>
                          setFlagged((f) => (ev.target.checked ? [...f, e.id] : f.filter((x) => x !== e.id)))
                        }
                      />
                      <span>
                        <span className="line-through decoration-danger/60">{e.original.trim() || "(space)"}</span>
                        {" → "}
                        <span>{e.replacement.trim() || "(removed)"}</span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            </fieldset>
          ) : null}
          <label className="flex flex-col gap-1.5 text-[12px] text-fg-muted">
            What changed? (optional)
            <textarea
              rows={2}
              maxLength={4000}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              className="rounded-md border border-border bg-bg px-3 py-2 text-sm text-fg"
            />
          </label>
          <label className="flex items-start gap-2 text-[12px] text-fg-muted">
            <input type="checkbox" className="mt-0.5 accent-[var(--accent)]" checked={includeTexts} onChange={(e) => setIncludeTexts(e.target.checked)} />
            Include the original and optimized text so the team can look at it. Off by default: without it only the
            rating and edit names are sent.
          </label>
          {send.isError ? (
            <p role="alert" className="text-[13px] text-danger">
              {send.error instanceof ApiError ? send.error.message : "Couldn't send. Try again."}
            </p>
          ) : null}
          <div>
            <Button type="submit" size="sm" variant="primary" loading={send.isPending}>
              Send rating
            </Button>
          </div>
        </form>
      ) : send.isError ? (
        <p role="alert" className="mt-2 text-[13px] text-danger">
          {send.error instanceof ApiError ? send.error.message : "Couldn't send. Try again."}
        </p>
      ) : null}
    </section>
  );
}
