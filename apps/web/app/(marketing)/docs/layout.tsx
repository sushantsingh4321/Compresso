import { DocsSidebar } from "@/features/site/docs-sidebar";
import { docsNav } from "@/lib/docs";

export default function DocsLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl px-6 py-10 md:flex md:gap-10">
      <DocsSidebar groups={docsNav()} />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
