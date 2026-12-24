"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";

import { useSendFeedback } from "./api";

const KINDS = [
  { value: "bug", label: "Something is broken" },
  { value: "idea", label: "An idea" },
  { value: "general", label: "Something else" },
] as const;

type Kind = (typeof KINDS)[number]["value"];

/** "Send feedback" button and its dialog. Sends the message and the page it was sent from. */
export function FeedbackButton({ className }: { className?: string }) {
  const pathname = usePathname();
  const dialog = useRef<HTMLDialogElement>(null);
  const send = useSendFeedback();
  const [kind, setKind] = useState<Kind>("bug");
  const [message, setMessage] = useState("");
  const [sent, setSent] = useState(false);

  useEffect(() => {
    const el = dialog.current;
    const onClose = () => {
      setSent(false);
      send.reset();
    };
    el?.addEventListener("close", onClose);
    return () => el?.removeEventListener("close", onClose);
  }, [send]);

  return (
    <>
      <button
        type="button"
        onClick={() => dialog.current?.showModal()}
        className={className ?? "w-full rounded-md px-2.5 py-1.5 text-left text-[13px] text-fg-muted hover:bg-surface-2 hover:text-fg"}
      >
        Send feedback
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="feedback-title"
        className="m-auto w-[min(92vw,440px)] rounded-lg border border-border bg-surface p-0 text-fg backdrop:bg-black/40"
      >
        <div className="p-5">
          <h2 id="feedback-title" className="text-base font-semibold">
            Send feedback
          </h2>
          {sent ? (
            <div className="mt-3">
              <p className="text-sm text-fg-muted">Thanks, it&apos;s been sent to the Compresso team.</p>
              <div className="mt-4 flex justify-end">
                <Button size="sm" onClick={() => dialog.current?.close()}>
                  Close
                </Button>
              </div>
            </div>
          ) : (
            <form
              className="mt-3 flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                send.mutate(
                  { kind, message, page: pathname },
                  {
                    onSuccess: () => {
                      setSent(true);
                      setMessage("");
                    },
                  },
                );
              }}
            >
              <fieldset className="flex flex-wrap gap-x-4 gap-y-1.5">
                <legend className="sr-only">Kind of feedback</legend>
                {KINDS.map((k) => (
                  <label key={k.value} className="flex items-center gap-1.5 text-[13px]">
                    <input
                      type="radio"
                      name="feedback-kind"
                      value={k.value}
                      checked={kind === k.value}
                      onChange={() => setKind(k.value)}
                      className="accent-[var(--accent)]"
                    />
                    {k.label}
                  </label>
                ))}
              </fieldset>
              <label className="flex flex-col gap-1.5 text-[13px] font-medium text-fg-muted">
                Message
                <textarea
                  required
                  minLength={3}
                  maxLength={4000}
                  rows={5}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  className="rounded-md border border-border bg-bg px-3 py-2 text-sm font-normal text-fg"
                />
              </label>
              <p className="text-[12px] text-fg-subtle">
                Sent with your account email and this page ({pathname}). Don&apos;t paste passwords or keys.
              </p>
              {send.isError ? (
                <p role="alert" className="text-[13px] text-danger">
                  {send.error instanceof ApiError ? send.error.message : "Couldn't send. Try again."}
                </p>
              ) : null}
              <div className="flex justify-end gap-2">
                <Button type="button" size="sm" variant="ghost" onClick={() => dialog.current?.close()}>
                  Cancel
                </Button>
                <Button type="submit" size="sm" variant="primary" loading={send.isPending} disabled={message.trim().length < 3}>
                  Send
                </Button>
              </div>
            </form>
          )}
        </div>
      </dialog>
    </>
  );
}
