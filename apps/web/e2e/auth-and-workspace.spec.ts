import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "a long enough password";

function uniqueEmail(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
}

async function signUp(page: Page, email: string, name = "Playwright") {
  await page.goto("/signup");
  await page.getByLabel("Name (optional)").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
}

test("protected routes redirect to sign-in and return afterwards", async ({ page }) => {
  const email = uniqueEmail("redirect");
  await signUp(page, email);
  await page.context().clearCookies();

  await page.goto("/workspace/prompt");
  await expect(page).toHaveURL(/\/login\?next=%2Fworkspace%2Fprompt/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/workspace\/prompt$/);
});

test("sign up, use the editor, sign out", async ({ page, isMobile }) => {
  await signUp(page, uniqueEmail("flow"));
  await expect(page.getByRole("heading", { name: "Welcome, Playwright" })).toBeVisible();
  await expect(page.getByText("No optimizations yet")).toBeVisible();

  await page.getByRole("link", { name: "Optimize text" }).click();
  await expect(page).toHaveURL(/\/workspace\/text$/);
  await page.getByRole("textbox", { name: "Original" }).fill("Utilize the available resources.\nThen stop.");
  const stats = page.locator("[aria-live=polite]");
  await expect(stats).toContainText("Words6");
  await expect(stats).toContainText("Lines2");
  // Optimization is not built yet and must not pretend to be.
  await expect(page.getByRole("button", { name: "Optimize" })).toBeDisabled();

  await page.getByRole("radio", { name: "Prompt" }).click();
  await expect(page.getByRole("radio", { name: "Prompt" })).toHaveAttribute("aria-checked", "true");

  if (isMobile) {
    await page.getByRole("tab", { name: "optimized" }).click();
    await expect(page.getByText("No optimized version")).toBeVisible();
    await page.getByRole("button", { name: "Menu" }).click();
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/workspace");
  await expect(page).toHaveURL(/\/login/);
});

test("wrong password shows the API error", async ({ page }) => {
  const email = uniqueEmail("bad");
  await signUp(page, email);
  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("not the password at all");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("form [role=alert]")).toHaveText("Incorrect email or password.");
});

test("client-side validation blocks short passwords", async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(uniqueEmail("short"));
  await page.getByLabel("Password").fill("short");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Use at least 12 characters.")).toBeVisible();
  await expect(page).toHaveURL(/\/signup$/);
});

test("theme preference persists without a flash", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Switch to light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});
