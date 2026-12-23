import { Badge } from "@/components/ui/badge";
import { phase as getPhase } from "@/lib/roadmap";

/**
 * Shown in place of a capability that has not been implemented yet.
 * Deliberately plain: no sample data, no disabled look-alike of the real UI.
 */
export function NotYetBuilt({
  phase,
  what,
  children,
}: {
  phase: number;
  what: string;
  children?: React.ReactNode;
}) {
  const p = getPhase(phase);
  return (
    <section
      aria-label={`${what} — not available yet`}
      className="mx-6 my-8 max-w-xl rounded-lg border border-dashed border-border-strong p-6"
    >
      <Badge>Phase {p.phase} · not built yet</Badge>
      <h2 className="mt-4 font-medium">{what}</h2>
      <p className="mt-2 text-sm leading-relaxed text-fg-muted">
        This arrives with <span className="text-fg">{p.title}</span>. Nothing on this screen is
        simulated in the meantime.
      </p>
      {children ? <div className="mt-4 text-sm text-fg-muted">{children}</div> : null}
    </section>
  );
}
