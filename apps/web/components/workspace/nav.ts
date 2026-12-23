export interface NavItem {
  href: string;
  label: string;
  /** Phase in which the screen becomes functional; omitted when it already works. */
  phase?: number;
  /** Shown only to server administrators. */
  admin?: boolean;
}

export const NAV: readonly NavItem[] = [
  { href: "/workspace", label: "Overview" },
  { href: "/workspace/new", label: "New Optimization" },
  { href: "/workspace/text", label: "Text Optimization" },
  { href: "/workspace/prompt", label: "Prompt Optimization" },
  { href: "/workspace/history", label: "History" },
  { href: "/workspace/projects", label: "Saved Projects" },
  { href: "/workspace/developer", label: "Developer API" },
  { href: "/workspace/plan", label: "Plan & Usage" },
  { href: "/workspace/settings", label: "Settings" },
  { href: "/workspace/admin", label: "Administration", admin: true },
] as const;

export function isActive(pathname: string, href: string): boolean {
  return href === "/workspace" ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}
