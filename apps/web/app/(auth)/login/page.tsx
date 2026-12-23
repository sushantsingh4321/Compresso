import type { Metadata } from "next";
import { Suspense } from "react";

import { LoginForm } from "@/features/auth/auth-form";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <>
      <h1 className="text-xl font-semibold tracking-tight">Sign in to Compresso</h1>
      <p className="mt-1 mb-6 text-sm text-fg-muted">Same meaning. Fewer tokens.</p>
      {/* useSearchParams reads request data, so it streams in behind a boundary. */}
      <Suspense fallback={<div className="h-[260px]" />}>
        <LoginForm />
      </Suspense>
      <p className="mt-6 text-center text-[12px] text-fg-subtle">
        Google and GitHub sign-in and password recovery arrive in Phase 4.
      </p>
    </>
  );
}
