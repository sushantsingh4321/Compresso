"use client";

import Link from "next/link";

import { buttonClasses } from "@/components/ui/button";
import { PageHeader } from "@/components/workspace/page-header";
import { useSession } from "@/features/auth/session";
import { GettingStarted } from "@/features/beta/getting-started";
import { OverviewMetrics } from "@/features/history/overview-metrics";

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
      <GettingStarted />
      <OverviewMetrics />
    </>
  );
}
