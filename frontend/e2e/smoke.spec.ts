import { expect, test } from "@playwright/test";

test("chromium starts and renders a heading", async ({ page }) => {
  await page.setContent("<h1>Detective AI</h1>");
  await expect(
    page.getByRole("heading", { name: "Detective AI" }),
  ).toBeVisible();
});
