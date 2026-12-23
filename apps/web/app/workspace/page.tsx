"use client";

import Link from "next/link";

import { buttonClasses } from "@/components/ui/button";
import { PageHeader } from "@/components/workspace/page-header";
import { useSession } from "@/features/auth/session";

export default function OverviewPage() {
  const session = useSession();
  const name = session.data?.user.display_name;
  return (
    <>
      <PageHeader
        title={name ? `Welcome, ${name}` : "Overview"}
        description={session.data ? `${session.data.workspace.name} workspace` : undefined}
        actions={
          <Link href="/workspace/new" className={buttonClasses("primary", "sm")}>
            New optimization
          </Link>
        }
      />
      {/* Metrics appear once optimizations exist (Phase 3). Until then: an honest empty state. */}
      <section className="mx-6 my-8 max-w-xl">
        <h2 className="font-medium">No optimizations yet</h2>
        <p className="mt-2 text-sm leading-relaxed text-fg-muted">
          Tokens saved, average reduction and estimated API savings will be calculated from your
          own optimization history. There is nothing to show until you run one.
        </p>
        <div className="mt-5 flex gap-2">
          <Link href="/workspace/text" className={buttonClasses("secondary", "sm")}>
            Optimize text
          </Link>
          <Link href="/workspace/prompt" className={buttonClasses("secondary", "sm")}>
            Optimize a prompt
          </Link>
        </div>
      </section>
    </>
  );
}
