import type { Metadata } from "next";

import { PageHeader } from "@/components/workspace/page-header";
import { AdminView } from "@/features/admin/admin-view";

export const metadata: Metadata = { title: "Administration" };

export default function AdminPage() {
  return (
    <>
      <PageHeader title="Administration" description="Accounts, plans and usage across this server." />
      <AdminView />
    </>
  );
}
