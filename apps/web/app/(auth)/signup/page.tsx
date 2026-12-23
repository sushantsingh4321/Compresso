import type { Metadata } from "next";
import { Suspense } from "react";

import { SignupForm } from "@/features/auth/auth-form";

export const metadata: Metadata = { title: "Create account" };

export default function SignupPage() {
  return (
    <>
      <h1 className="text-xl font-semibold tracking-tight">Create your account</h1>
      <p className="mt-1 mb-6 text-sm text-fg-muted">A personal workspace is created for you.</p>
      <Suspense fallback={<div className="h-[340px]" />}>
        <SignupForm />
      </Suspense>
    </>
  );
}
