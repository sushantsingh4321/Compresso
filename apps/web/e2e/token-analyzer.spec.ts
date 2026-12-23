import { expect, test } from "@playwright/test";

const PASSWORD = "a long enough password";

test.beforeEach(async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(`tok-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
});

test("exact token count, microscope and insights for an OpenAI model", async ({ page, isMobile }) => {
  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4");
  await page.getByRole("textbox", { name: "Original" }).fill("tiktoken is great!");
  // Published cl100k_base result for this string: 6 tokens.
  const stats = page.locator("[aria-live=polite]").first();
  await expect(stats).toContainText("Tokens6");
  await expect(stats).toContainText("exact");

  if (isMobile) await page.getByRole("tab", { name: "Tokens" }).click();
  else await page.getByRole("tablist", { name: "Original views" }).getByRole("tab", { name: "Tokens" }).click();
  const token = page.locator("[data-s='0']");
  await token.click();
  await expect(page.getByRole("cell", { name: "83", exact: true })).toBeVisible(); // id of "t"

  if (isMobile) await page.getByRole("tab", { name: "Insights" }).click();
  await expect(page.getByText("Characters / token")).toBeVisible();
});

test("model comparison counts each model with its own tokenizer", async ({ page, isMobile }) => {
  await page.goto("/workspace/text");
  await page.getByRole("textbox", { name: "Original" }).fill("Utilize the available resources to accomplish the objective.");
  if (isMobile) await page.getByRole("tab", { name: "Insights" }).click();
  await page.getByRole("button", { name: /^Compare/ }).click();
  const table = page.getByRole("table").filter({ hasText: "Tokenizer" });
  await expect(table).toContainText("o200k_base");
  await expect(table).toContainText("gemma3");
  await expect(table).toContainText("cl100k_base");
});

test("Claude models are not counted until the user asks", async ({ page }) => {
  await page.goto("/workspace/text");
  const option = page.locator("option[value='claude-opus-5-5']");
  // Without server credentials the option is disabled and explains why.
  await expect(option).toBeDisabled();
  await expect(option).toContainText("needs provider credentials");
});

test("boundaries stay aligned after emoji and across lines", async ({ page, isMobile }) => {
  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4");
  await page.getByRole("textbox", { name: "Original" }).fill("👍👨‍👩‍👧 tiktoken is great!\nSecond line");
  await expect(page.locator("[aria-live=polite]").first()).toContainText("exact");
  if (isMobile) await page.getByRole("tab", { name: "Tokens" }).click();
  else await page.getByRole("tablist", { name: "Original views" }).getByRole("tab", { name: "Tokens" }).click();
  // Each token renders exactly its own text: " great" stays whole after astral characters.
  await expect(page.locator("[data-s]", { hasText: /^ great$/ })).toHaveCount(1);
  await expect(page.locator("[data-s]", { hasText: /^Second$/ })).toHaveCount(1);
});
