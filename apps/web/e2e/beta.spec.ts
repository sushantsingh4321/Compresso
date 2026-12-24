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

async function openNav(page: Page, isMobile: boolean) {
  if (isMobile) await page.getByRole("button", { name: "Menu" }).click();
}

test("getting started follows what the user has done", async ({ page }) => {
  await signUp(page, "onboard");
  const progress = page.getByTestId("onboarding-progress");
  await expect(progress).toHaveText("0 of 5 done");

  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  const analyzed = page.waitForResponse((r) => r.url().endsWith("/api/v1/analyze") && r.ok());
  await page.getByRole("button", { name: "Try a sample text" }).click();
  await expect(page.getByRole("textbox", { name: "Original" })).toHaveValue(/vendor is going to be late/);
  await analyzed;
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();

  await page.goto("/workspace");
  // Typing in the editor counted tokens (analyze) and the button optimized.
  await expect(progress).toHaveText("2 of 5 done");
  await expect(page.getByRole("link", { name: /Optimize a text or prompt \(done\)/ })).toBeVisible();
  await page.getByRole("button", { name: "Hide" }).click();
  await expect(page.getByRole("button", { name: "Show getting started" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Show getting started" })).toBeVisible();
});

test("send feedback and rate a result", async ({ page, isMobile }) => {
  await signUp(page, "feedback");
  await openNav(page, isMobile);
  await page.getByRole("button", { name: "Send feedback" }).click();
  const dialog = page.getByRole("dialog", { name: "Send feedback" });
  await dialog.getByLabel("An idea").check();
  await dialog.getByLabel("Message").fill("Please add a German phrasebook.");
  await dialog.getByRole("button", { name: "Send" }).click();
  await expect(dialog.getByText("Thanks, it's been sent")).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();

  await page.goto("/workspace/prompt");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  await page.getByRole("button", { name: "Try a sample prompt" }).click();
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();
  if (isMobile) await page.getByRole("tab", { name: "Optimized" }).click();
  await page.getByRole("tab", { name: "Result" }).click();
  await page.getByRole("button", { name: "No, meaning changed" }).click();
  await page.getByRole("group", { name: "Which edits changed it? (optional)" }).getByRole("checkbox").first().check();
  await page.getByRole("button", { name: "Send rating" }).click();
  await expect(page.getByText("Thanks: your rating helps")).toBeVisible();
});

test("an administrator invites a tester and reads feedback and savings", async ({ page, isMobile }) => {
  test.skip(!process.env.COMPRESSO_DATABASE_URL, "needs COMPRESSO_DATABASE_URL to grant admin with the CLI");
  const admin = await signUp(page, "beta-admin");
  execFileSync("uv", ["run", "python", "-m", "scripts.set_admin", admin], {
    cwd: path.resolve(__dirname, "../../api"),
    env: process.env,
    stdio: "pipe",
  });
  // Something to measure.
  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  await page.getByRole("button", { name: "Try a sample text" }).click();
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();

  await page.goto("/workspace/admin");
  await page.getByRole("radio", { name: "Private beta" }).click();
  await page.getByLabel("Note (optional)").fill(`e2e ${admin}`);
  await page.getByRole("button", { name: "Create invitation" }).click();
  const link = page.getByTestId("invite-link");
  await expect(link).toContainText("/signup?invite=inv_");
  const row = page.getByRole("table", { name: "Invitations" }).getByRole("row").filter({ hasText: `e2e ${admin}` });
  await expect(row).toContainText("active");
  await row.getByRole("button", { name: "Withdraw" }).click();
  await expect(row).toContainText("revoked");

  await expect(page.getByTestId("savings-summary")).toBeVisible();
  await expect(page.getByTestId("eval-summary")).toContainText("Changes caught");
  if (!isMobile) await expect(page.getByRole("table", { name: "Savings by Level" })).toContainText("balanced");
});
