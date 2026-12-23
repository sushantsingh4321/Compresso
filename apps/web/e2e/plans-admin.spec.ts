import { execFileSync } from "node:child_process";
import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "a long enough password";

async function signUp(page: Page, prefix: string): Promise<string> {
  const email = `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
  return email;
}

test("plan page shows metered usage against the plan's limits", async ({ page, isMobile }) => {
  await signUp(page, "plan");
  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  await page.getByRole("textbox", { name: "Original" }).fill("In order to plan, we met prior to the launch.");
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();

  await page.goto("/workspace/plan");
  await expect(page.getByRole("heading", { name: "Free plan" })).toBeVisible();
  await expect(page.getByRole("meter", { name: "Optimizations" })).toHaveAttribute("aria-valuenow", "1");
  await expect(page.getByText("Payments are not set up on this server")).toBeVisible();
  await expect(page.getByRole("table", { name: "Plan limits per month" })).toContainText("Pro");
  // Not an administrator: no admin link, and the page explains how access is granted.
  await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
  // On desktop the nav is rendered, so a missing link means it is hidden, not absent.
  if (!isMobile) await expect(page.getByRole("link", { name: "Plan & Usage" })).toBeVisible();
  await page.goto("/workspace/admin");
  await expect(page.getByText("This page is for administrators")).toBeVisible();
});

test("an administrator changes a plan and suspends an account", async ({ page, browser, isMobile }) => {
  test.skip(!process.env.COMPRESSO_DATABASE_URL, "needs COMPRESSO_DATABASE_URL to grant admin with the CLI");
  const userContext = await browser.newContext();
  const userPage = await userContext.newPage();
  const target = await signUp(userPage, "target");

  const admin = await signUp(page, "admin");
  execFileSync("uv", ["run", "python", "-m", "scripts.set_admin", admin], {
    cwd: path.resolve(__dirname, "../../api"),
    env: process.env,
    stdio: "pipe",
  });

  await page.goto("/workspace/admin");
  if (!isMobile) await expect(page.getByRole("link", { name: "Administration" })).toBeVisible();
  await page.getByRole("searchbox", { name: "Search users" }).fill(target);
  const row = page.getByRole("table", { name: "Users" }).getByRole("row").filter({ hasText: target });
  await expect(row).toHaveCount(1);
  await row.getByRole("combobox", { name: `Plan for ${target}` }).selectOption("pro");
  await expect(row.getByRole("combobox", { name: `Plan for ${target}` })).toHaveValue("pro");

  await userPage.goto("/workspace/plan");
  await expect(userPage.getByRole("heading", { name: "Pro plan" })).toBeVisible();

  await row.getByRole("button", { name: "Suspend" }).click();
  await expect(row).toContainText("suspended");
  await expect(page.getByRole("list", { name: "Audit events" })).toContainText("Plan free → pro");
  await expect(page.getByRole("list", { name: "Audit events" })).toContainText("Status active → suspended");

  await userPage.goto("/workspace/plan");
  await expect(userPage).toHaveURL(/\/login/);
  await userContext.close();
});
