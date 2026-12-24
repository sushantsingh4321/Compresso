import type { Metadata } from "next";

import { Pricing } from "@/features/site/pricing";

export const metadata: Metadata = { title: "Pricing" };

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">Pricing</h1>
      <p className="mt-2 mb-8 max-w-xl text-fg-muted">Plans and their monthly limits, as set on this server.</p>
      <Pricing />
    </div>
  );
}
