"use client";

import type { DocumentOut } from "@compresso/shared-contracts";
import { useMutation } from "@tanstack/react-query";
import { useRef } from "react";

import { Button } from "@/components/ui/button";
import { ApiError, toApiError } from "@/lib/api";

export type { DocumentOut };

export const ACCEPT = ".txt,.md,.markdown,.docx,.pdf";

export async function extractDocument(file: File): Promise<DocumentOut> {
  const form = new FormData();
  form.append("file", file);
  let response: Response;
  try {
    response = await fetch("/api/v1/documents/extract", { method: "POST", body: form, credentials: "same-origin" });
  } catch {
    throw new ApiError({ status: 0, code: "network_error", message: "Could not reach Compresso. Check your connection." });
  }
  if (!response.ok) throw await toApiError(response);
  return (await response.json()) as DocumentOut;
}

/** A button that reads a document's text into the editor. The file itself is not stored. */
export function UploadButton({ onLoaded }: { onLoaded: (doc: DocumentOut) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const upload = useMutation({ mutationFn: extractDocument, onSuccess: onLoaded });

  return (
    <div className="flex flex-col items-start gap-1">
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        aria-label="Document to upload"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) upload.mutate(file);
          e.target.value = "";
        }}
      />
      <Button
        size="sm"
        variant="secondary"
        loading={upload.isPending}
        onClick={() => input.current?.click()}
        title="Load the text of a .txt, .md, .docx or .pdf file (up to 5 MB). The file is not stored."
      >
        Upload file
      </Button>
      {upload.isError ? (
        <p role="alert" className="max-w-64 text-[11px] text-danger">
          {upload.error instanceof ApiError ? upload.error.message : "Upload failed."}
        </p>
      ) : null}
    </div>
  );
}
