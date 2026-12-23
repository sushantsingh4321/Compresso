import { expect, request, test } from "@playwright/test";

const PASSWORD = "a long enough password";

test("create an API key, call the API with it, see usage, revoke it", async ({ page, baseURL }) => {
  await page.goto("/signup");
  await page.getByLabel("Email").fill(`dev-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/workspace$/);

  await page.goto("/workspace/developer");
  await expect(page.getByText("No API-key requests in the last 30 days.")).toBeVisible();
  await page.getByLabel("Key name").fill("E2E");
  await page.getByRole("button", { name: "Create key" }).click();
  const secret = (await page.getByTestId("new-key").textContent()) ?? "";
  expect(secret).toMatch(/^cmp_/);
  await expect(page.getByText(`Bearer ${secret}`)).toBeVisible();

  // A separate client with no cookies: the key alone authenticates.
  const ctx = await request.newContext({ baseURL });
  const r = await ctx.post("/api/v1/analyze", {
    headers: { Authorization: `Bearer ${secret}` },
    data: { text: "Hello world", models: ["gpt-4o"], include_tokens: false, include_insights: false },
  });
  expect(r.status()).toBe(200);
  expect((await r.json()).results[0].token_count).toBeGreaterThan(0);
  expect((await ctx.get("/api/v1/history", { headers: { Authorization: `Bearer ${secret}` } })).status()).toBe(401);

  await page.getByRole("button", { name: "I've stored it" }).click();
  await expect(page.getByTestId("new-key")).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId("usage-requests")).toHaveText("1");
  await expect(page.getByRole("table", { name: "Usage by endpoint" })).toContainText("POST /api/v1/analyze");

  const row = page.getByRole("table", { name: "API keys" }).getByRole("row").filter({ hasText: "E2E" });
  await row.getByRole("button", { name: "Revoke" }).click();
  await row.getByRole("button", { name: "Revoke E2E" }).click();
  await expect(row).toContainText("revoked");

  const denied = await ctx.post("/api/v1/analyze", {
    headers: { Authorization: `Bearer ${secret}` },
    data: { text: "Hello", models: ["gpt-4o"] },
  });
  expect(denied.status()).toBe(401);
  expect((await denied.json()).error.code).toBe("api_key_revoked");
  await ctx.dispose();
});
