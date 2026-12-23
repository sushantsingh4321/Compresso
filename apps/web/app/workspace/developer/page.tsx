import type { Metadata } from "next";

import { NotYetBuilt } from "@/components/workspace/not-yet-built";
import { PageHeader } from "@/components/workspace/page-header";

export const metadata: Metadata = { title: "Developer API" };

export default function DeveloperPage() {
  return (
    <>
      <PageHeader title="Developer API" description="API keys, usage and request history." />
      <NotYetBuilt phase={5} what="API keys and the public optimization API">
        The endpoints that exist today are documented from the running code at{" "}
        <a href="/api/docs" className="text-fg underline underline-offset-4">
          /api/docs
        </a>
        .
      </NotYetBuilt>
    </>
  );
}
