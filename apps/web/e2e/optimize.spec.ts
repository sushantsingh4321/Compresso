import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "a long enough password";

test.beforeEach(async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(`opt-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
});

const TEXT =
  "In order to finish the report, we are in the process of reviewing a large number of files. " +
  "Due to the fact that the deadline is 5 March 2026, we cannot wait.";

async function optimize(page: Page) {
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();
}

test("optimize text, review edits, undo and use the result", async ({ page, isMobile }) => {
  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  await page.getByRole("textbox", { name: "Original" }).fill(TEXT);
  await optimize(page);

  const tokens = page.getByTestId("optimized-tokens");
  await expect(tokens).toContainText("exact");
  await expect(page.getByText("checks passed")).toBeVisible();
  const before = await page.getByTestId("tokens-saved").innerText();

  // Reject one edit: the result is recounted exactly.
  await page.getByRole("button", { name: /edit: In order to to To/ }).click();
  const card = page.getByRole("region", { name: "Selected edit" });
  await expect(card).toContainText("“in order to” means “to”");
  await card.getByRole("button", { name: "Reject" }).click();
  await expect(page.locator("[data-edit][data-decision=rejected]")).toHaveCount(1);
  await expect(page.getByTestId("tokens-saved")).not.toHaveText(before);

  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.locator("[data-edit][data-decision=rejected]")).toHaveCount(0);
  await expect(page.getByTestId("tokens-saved")).toHaveText(before);

  // The result keeps the date and the negation.
  await page.getByRole("tab", { name: "Result" }).click();
  const result = page.getByLabel("Optimized text");
  await expect(result).toContainText("5 March 2026");
  await expect(result).toContainText("cannot wait");
  await expect(result).toContainText("To finish the report, we are reviewing many files.");

  await page.getByRole("tab", { name: "Checks" }).click();
  await expect(page.getByRole("cell", { name: "Negations" })).toBeVisible();

  await page.getByRole("button", { name: "Use this text" }).click();
  if (isMobile) await expect(page.getByRole("tab", { name: "Edit", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("textbox", { name: "Original" })).toHaveValue(/^To finish the report/);
  if (isMobile) await page.getByRole("tab", { name: "Optimized" }).click();
  await expect(page.getByText("The text or settings changed since this result.")).toBeVisible();
});

test("prompt mode leaves code and variables untouched", async ({ page }) => {
  await page.goto("/workspace/prompt");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  const prompt = [
    "I would like you to summarize {document} in order to help the reader.",
    "```",
    "in order to   keep  this",
    "```",
    "Please reply in JSON.",
  ].join("\n");
  await page.getByRole("textbox", { name: "Original" }).fill(prompt);
  await optimize(page);
  await page.getByRole("tab", { name: "Result" }).click();
  const result = page.getByLabel("Optimized text");
  await expect(result).toHaveText(
    ["Summarize {document} to help the reader.", "```", "in order to   keep  this", "```", "Reply in JSON."].join("\n"),
  );
});

test("Claude rewriting points to adding a key", async ({ page }) => {
  await page.goto("/workspace/text");
  const toggle = page.getByRole("checkbox", { name: /Claude rewrite/ });
  await expect(toggle).toBeDisabled();
  await expect(page.getByText("(needs a key)")).toBeVisible();
  await page.getByRole("link", { name: "Add key" }).click();
  await expect(page).toHaveURL(/\/workspace\/settings/);
  await expect(page.getByRole("heading", { name: "Provider keys" })).toBeVisible();
  // A key that isn't an Anthropic key is refused before anything is sent to Anthropic.
  await page.getByRole("button", { name: "Add key" }).click();
  await page.getByLabel("Anthropic API key").fill("sk-proj-not-an-anthropic-key-0000");
  await page.getByRole("button", { name: "Check and save" }).click();
  await expect(page.getByText(/does not look like an Anthropic API key/)).toBeVisible();
  await expect(page.getByText("not connected")).toBeVisible();
});
