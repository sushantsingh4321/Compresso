import type { CountKind } from "@compresso/shared-contracts";

import { Badge } from "@/components/ui/badge";

const LABEL: Record<CountKind, string> = {
  exact_local: "exact",
  provider_reported: "provider-reported",
  estimated: "estimate",
};

const TITLE: Record<CountKind, string> = {
  exact_local: "Counted by the model's own tokenizer on Compresso's server.",
  provider_reported: "Reported by the provider's token-counting API. No token IDs or boundaries.",
  estimated: "An approximation, not an exact count.",
};

export function CountKindBadge({ kind }: { kind: CountKind }) {
  return (
    <span title={TITLE[kind]}>
      <Badge tone={kind === "exact_local" ? "success" : kind === "provider_reported" ? "accent" : "warning"}>
        {LABEL[kind]}
      </Badge>
    </span>
  );
}
