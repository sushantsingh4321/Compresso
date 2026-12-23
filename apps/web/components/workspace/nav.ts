export interface NavItem {
  href: string;
  label: string;
  /** Phase in which the screen becomes functional; omitted when it already works. */
  phase?: number;
}

export const NAV: readonly NavItem[] = [
  { href: "/workspace", label: "Overview" },
  { href: "/workspace/new", label: "New Optimization" },
  { href: "/workspace/text", label: "Text Optimization" },
  { href: "/workspace/prompt", label: "Prompt Optimization" },
  { href: "/workspace/history", label: "History", phase: 3 },
  { href: "/workspace/projects", label: "Saved Projects", phase: 4 },
  { href: "/workspace/developer", label: "Developer API", phase: 5 },
  { href: "/workspace/settings", label: "Settings" },
] as const;

export function isActive(pathname: string, href: string): boolean {
  return href === "/workspace" ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}
