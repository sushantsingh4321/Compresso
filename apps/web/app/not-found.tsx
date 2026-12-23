import Link from "next/link";

import { buttonClasses } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
      <p className="font-mono text-[13px] text-fg-subtle">404</p>
      <h1 className="text-xl font-semibold tracking-tight">This page doesn&apos;t exist</h1>
      <Link href="/" className={buttonClasses("secondary", "sm")}>
        Go home
      </Link>
    </main>
  );
}
