"use client";

import { useSupport } from "./api";

/** The server's support address, when COMPRESSO_SUPPORT_EMAIL is set. */
export function SupportEmail({ fallback }: { fallback: React.ReactNode }) {
  const support = useSupport();
  const email = support.data?.email;
  if (!email) return <>{fallback}</>;
  return (
    <a href={`mailto:${email}`} className="text-fg underline-offset-4 hover:underline">
      {email}
    </a>
  );
}
