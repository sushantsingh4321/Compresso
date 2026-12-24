import { expect, test } from "@playwright/test";

const PASSWORD = "a long enough password";

test.beforeEach(async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(`hist-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);
});

const TEXT =
  "In order to finish the report, we are in the process of reviewing a large number of files. " +
  "Due to the fact that the deadline is 5 March 2026, we cannot wait.";

test("compare costs, save a result, see it in history and the overview, delete it", async ({ page }) => {
  await expect(page.getByText("No saved optimizations yet")).toBeVisible();

  await page.goto("/workspace/text");
  await page.getByRole("combobox", { name: "Model" }).selectOption("gpt-4o");
  await page.getByRole("textbox", { name: "Original" }).fill(TEXT);
  await page.getByRole("button", { name: "Optimize", exact: true }).click();
  await expect(page.getByTestId("tokens-saved")).toBeVisible();

  // Costs per model: listed prices where published, a prompt for a price elsewhere.
  await page.getByRole("tab", { name: "Models & cost" }).click();
  const table = page.getByRole("table", { name: "Cost by model" });
  const gpt4o = table.getByRole("row").filter({ hasText: "GPT-4o" });
  await expect(gpt4o).toContainText("$2.50 / 1M");
  const gpt5 = table.getByRole("row").filter({ hasText: "GPT-5" });
  await expect(gpt5.getByRole("textbox")).toHaveAttribute("placeholder", "enter price");
  await expect(gpt5).toContainText("Not listed on OpenAI's current pricing page.");
  await gpt5.getByRole("textbox").fill("1.25");
  await expect(gpt5.getByTestId("monthly")).toContainText("saves $");
  await expect(page.getByRole("link", { name: "developers.openai.com" })).toBeVisible();

  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("link", { name: "Saved" })).toBeVisible();

  await page.goto("/workspace/history");
  await expect(page.getByText("1 saved result")).toBeVisible();
  await page.getByRole("button", { name: /In order to finish the report/ }).click();
  const detail = page.getByRole("region", { name: "Saved result", exact: true });
  await expect(detail).toContainText("checks passed");
  await expect(detail).toContainText("To finish the report, we are reviewing many files.");

  await page.goto("/workspace");
  await expect(page.getByText("Saved results", { exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: /gpt-4o/ })).toBeVisible();

  await page.goto("/workspace/history");
  await page.getByRole("button", { name: "Delete all" }).click();
  await page.getByRole("button", { name: "Delete all 1" }).click();
  await expect(page.getByText("Nothing saved yet")).toBeVisible();
});
