import { execFileSync } from "node:child_process";
import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "a long enough password";

async function signUp(page: Page, prefix: string): Promise<string> {
  const email = `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  await page.goto("/signup");
  await expect(page.getByRole("link", { name: "Privacy" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
  return email;
}

test("public pages: pricing, privacy, support", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("contentinfo").getByRole("link", { name: "Pricing" }).click();
  await expect(page).toHaveURL(/\/pricing$/);
  await expect(page.getByText("Free during the beta.")).toBeVisible();
  const free = page.getByRole("region", { name: "Free" });
  await expect(free.getByText("$0")).toBeVisible();
  // Limits come from the API's plan definitions.
  await expect(free.getByRole("row", { name: /Optimizations\s+500/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Pro" }).getByText("Not for sale yet")).toBeVisible();

  await page.getByRole("contentinfo").getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Privacy" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "When text goes to Anthropic" })).toBeVisible();

  await page.getByRole("contentinfo").getByRole("link", { name: "Support" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Support" })).toBeVisible();
  await expect(page.getByText("there is no guaranteed response time yet")).toBeVisible();
});

test("documentation centre renders the repository's docs", async ({ page, isMobile }) => {
  await page.goto("/docs");
  await expect(page.getByRole("heading", { level: 1, name: "Compresso documentation" })).toBeVisible();
  if (isMobile) await page.getByText("Documentation menu").click();
  const nav = isMobile ? page.locator("details") : page.getByRole("navigation", { name: "Documentation" });
  await nav.getByRole("link", { name: "API tutorial" }).click();
  await expect(page).toHaveURL(/\/docs\/guides\/api-tutorial$/);
  await expect(page.getByRole("heading", { level: 1, name: "API tutorial" })).toBeVisible();
  // A link between markdown files lands on the right page and section.
  await page.getByRole("link", { name: "troubleshooting" }).first().click();
  await expect(page).toHaveURL(/\/docs\/guides\/troubleshooting$/);
  await page.goto("/docs/guides/troubleshooting#google-and-github-sign-in");
  await expect(page.locator("#google-and-github-sign-in")).toBeInViewport();
  await page.goto("/docs/guides/no-such-page");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
  await expect(page.getByRole("heading", { name: "This page doesn't exist" })).toBeVisible();
});

test("browser errors reach the administrators' Operations view", async ({ page }) => {
  test.skip(!process.env.COMPRESSO_DATABASE_URL, "needs COMPRESSO_DATABASE_URL to grant admin with the CLI");
  const admin = await signUp(page, "ops-admin");
  execFileSync("uv", ["run", "python", "-m", "scripts.set_admin", admin], {
    cwd: path.resolve(__dirname, "../../api"),
    env: process.env,
    stdio: "pipe",
  });
  const marker = `e2e failure ${Date.now()}`;
  const reported = page.waitForResponse((r) => r.url().endsWith("/api/v1/client-errors") && r.status() === 204);
  await page.evaluate((message) => {
    setTimeout(() => {
      throw new Error(message);
    });
  }, marker);
  await reported;

  await page.goto("/workspace/admin");
  await page.getByRole("radio", { name: "Operations" }).click();
  await expect(page.getByRole("list", { name: "Checks" }).getByText("Database", { exact: true })).toBeVisible();
  await expect(page.getByRole("list", { name: "Checks" }).getByText("Not configured").first()).toBeVisible();
  await expect(page.getByRole("table", { name: "Requests by route" })).toContainText("GET /api/v1/auth/me");
  const group = page.getByRole("list", { name: "Error groups" }).getByRole("listitem").filter({ hasText: marker });
  await expect(group).toContainText("Browser");
  await expect(group).toContainText("1 account");
});
