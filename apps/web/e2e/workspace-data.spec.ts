import { expect, test } from "@playwright/test";

const PASSWORD = "a long enough password";

let email = "";

test.beforeEach(async ({ page }) => {
  email = `data-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
});

test("upload a document, save it into a project, export, then delete the account", async ({ page }) => {
  // Document upload fills the editor; the file is not stored.
  await page.goto("/workspace/text");
  await page.getByLabel("Document to upload").setInputFiles({
    name: "notes.md",
    mimeType: "text/markdown",
    buffer: Buffer.from("# Notes\n\nIn order to plan, we met prior to the launch. We cannot wait.\n"),
  });
  await expect(page.getByRole("status").filter({ hasText: "notes.md" })).toContainText("not stored");
  await expect(page.getByRole("textbox", { name: "Original" })).toHaveValue(/In order to plan/);

  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("link", { name: "Saved" })).toBeVisible();

  // Create a project and move the result into it.
  await page.goto("/workspace/projects");
  await page.getByLabel("New project").fill("Launch notes");
  await page.getByRole("button", { name: "Create" }).click();
  await expect(page.getByRole("button", { name: /Launch notes/ })).toContainText("0 saved results");

  await page.goto("/workspace/history");
  await page.getByRole("button", { name: /# Notes/ }).click();
  await page.getByRole("combobox", { name: "Project" }).selectOption({ label: "Launch notes" });

  await page.goto("/workspace/projects");
  await page.getByRole("button", { name: /Launch notes/ }).click();
  await expect(page.getByRole("button", { name: /Launch notes/ })).toContainText("1 saved result");
  await expect(page.getByRole("region", { name: "Project", exact: true })).toContainText("1 saved result");

  // Settings: providers say they are not configured; retention and export work.
  await page.goto("/workspace/settings");
  await expect(page.getByText("not configured on this server").first()).toBeVisible();
  await expect(page.getByText("Stored now: 1 saved result, 1 project.")).toBeVisible();
  await page.getByRole("combobox", { name: "Keep saved results" }).selectOption("30");
  await page.getByRole("button", { name: "Save and delete older results" }).click();
  await expect(page.getByRole("combobox", { name: "Keep saved results" })).toHaveValue("30");

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export my data (JSON)" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^compresso-export-\d{8}\.json$/);

  await page.getByRole("button", { name: "Delete account…" }).click();
  await page.getByLabel(`Type ${email} to confirm`).fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Incorrect email or password")).toBeVisible();
});

test("sign-in page shows providers as not configured and explains OAuth errors", async ({ page }) => {
  await page.context().clearCookies();
  await page.goto("/login?oauth_error=account_exists");
  await expect(page.getByText("An account with this email already exists")).toBeVisible();
  await expect(page.getByText("Google · not configured")).toBeVisible();
  await expect(page.getByText("GitHub · not configured")).toBeVisible();
});
