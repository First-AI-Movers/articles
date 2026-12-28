import { test, expect } from "@playwright/test";

/** Until its script is ready, a form must not send what the visitor typed. */
const FORMS = [
  { path: "/ask/", script: "**/ask.js*", button: "#ask-submit", field: "#ask-question" },
  { path: "/assess/", script: "**/assess.js*", button: "#assess-submit", field: "#assess-form textarea" },
];

for (const { path, script, button, field } of FORMS) {
  test(`${path} sends nothing when its script did not load`, async ({ page }) => {
    await page.route(script, (route) => route.abort());
    await page.goto(path);
    await expect(page.locator(button)).toBeDisabled();
    await page.locator(field).first().fill("a private note");
    const address = page.url();
    await page.locator(button).click({ force: true });
    if (path === "/assess/") {
      await page.locator("#assess-form input[type=radio]").first().press("Enter");
    }
    await page.waitForTimeout(300);
    expect(page.url()).toBe(address);
  });

  test(`${path} turns its button on when the script is ready`, async ({ page }) => {
    await page.goto(path);
    await expect(page.locator(button)).toBeEnabled();
  });
}
