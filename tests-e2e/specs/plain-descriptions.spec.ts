import { test, expect } from '@playwright/test';

const markup = /\*\*|\]\(http|`/;

for (const path of [
  '/nl/articles/openai-agent-stack-consulting-need/',
  '/articles/ai-agents-the-new-team-members-you-didnt-know-you-had-e6db016c8b6e/',
]) {
  test(`plain search and social descriptions on ${path}`, async ({ page }) => {
    await page.goto(path);
    const description = page.locator('meta[name="description"]');
    await expect(description).toHaveAttribute('content', /\S/);
    const text = (await description.getAttribute('content'))!;
    expect(text).not.toMatch(markup);
    expect(Array.from(text).length).toBeLessThanOrEqual(280);
    await expect(page.locator('meta[property="og:description"]')).toHaveAttribute('content', text);
    await expect(page.locator('meta[name="twitter:description"]')).toHaveAttribute('content', text);
  });
}

test('topic cards show plain summaries', async ({ page }) => {
  await page.goto('/topics/ai-agents/');
  const summaries = page.locator('article.card .summary');
  await expect(summaries.first()).toBeVisible();
  for (const text of await summaries.allTextContents()) {
    expect(text).not.toMatch(markup);
  }
});
