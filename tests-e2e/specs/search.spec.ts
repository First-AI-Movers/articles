import { test, expect } from '@playwright/test';

test.describe('Search', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    // Wait for search index to load
    const search = page.getByRole('searchbox', { name: /Search articles/i });
    await search.fill('');
    // Small delay to allow index.json fetch to start
    await page.waitForTimeout(300);
  });

  test('search for "governance" returns results', async ({ page }) => {
    const search = page.getByRole('searchbox', { name: /Search articles/i });
    await search.fill('governance');

    const results = page.locator('#search-results .search-result');
    await expect(results.first()).toBeVisible({ timeout: 5000 });
    const count = await results.count();
    expect(count).toBeGreaterThan(0);
  });

  test('nonsense query shows empty state', async ({ page }) => {
    const search = page.getByRole('searchbox', { name: /Search articles/i });
    await search.fill('xyznonsense12345');

    const empty = page.locator('#search-results .search-empty');
    await expect(empty).toBeVisible({ timeout: 5000 });
    await expect(empty).toContainText(/No articles found/i);
  });

  test('search works on topics index page', async ({ page }) => {
    await page.goto('/topics/');
    const search = page.getByRole('searchbox', { name: /Search articles/i });
    await search.fill('strategy');

    const results = page.locator('#search-results .search-result');
    await expect(results.first()).toBeVisible({ timeout: 5000 });
    const count = await results.count();
    expect(count).toBeGreaterThan(0);
  });
});

test.describe('Search while the index is still loading', () => {
  // The service worker would answer index.json from its cache and skip the delay.
  test.use({ serviceWorkers: 'block' });

  test('a query typed before the index has loaded is answered when it arrives', async ({ page }) => {
    let release: () => void = () => {};
    const held = new Promise<void>((resolve) => { release = resolve; });
    await page.route('**/index.json', async (route) => { await held; await route.continue(); });
    await page.goto('/');
    await page.getByRole('searchbox', { name: /Search articles/i }).fill('governance');
    try {
      await expect(page.locator('#search-results')).toHaveText('Loading...');
    } finally {
      release();
    }
    await expect(page.locator('#search-results .search-result').first()).toBeVisible({ timeout: 5000 });
  });
});

test.describe('Search results', () => {
  test.use({ serviceWorkers: 'block' });

  for (const path of ['/', '/topics/']) {
    test(`clearing search empties the results on ${path}`, async ({ page }) => {
      await page.goto(path);
      const search = page.getByRole('searchbox', { name: /Search articles/i });
      const results = page.locator('#search-results');
      await search.fill('ai');
      await expect(results.locator('.search-result').first()).toBeVisible();
      await search.clear();
      await expect(results).toBeEmpty();
      await search.fill('   ');
      await page.waitForTimeout(300); // allow the input debounce to finish
      await expect(results).toBeEmpty();
    });

    test(`shows all matches in batches on ${path}`, async ({ page }) => {
      const articles = Array.from({ length: 53 }, (_, i) => ({
        title: `AI GDPR ${i + 1}`, slug: `article-${i + 1}`,
      }));
      await page.route('**/index.json', route => route.fulfill({ json: { articles } }));
      await page.goto(path);
      const search = page.getByRole('searchbox', { name: /Search articles/i });
      const results = page.locator('#search-results');
      const more = results.getByRole('button', { name: /show more/i });
      await search.fill('gdpr');
      for (const shown of [25, 50, 53]) {
        if (shown > 25) await more.click();
        await expect(results.getByText(`${shown} of 53 shown`, { exact: true })).toBeVisible();
        await expect(results.locator('.search-result')).toHaveCount(shown);
        await expect(results.getByRole('link').last()).toHaveText(`AI GDPR ${shown}`);
      }
      await expect(more).toHaveCount(0);
      await search.fill('ai');
      await expect(results.locator('.search-result')).toHaveCount(25);
    });
  }

  test('displays markup in a title as literal text', async ({ page }) => {
    const title = 'Claude <em>notes</em> &amp; examples';
    await page.route('**/index.json', route => route.fulfill({
      json: { articles: [{ title, slug: 'notes' }] },
    }));
    await page.goto('/');
    await page.getByRole('searchbox', { name: /Search articles/i }).fill('claude');
    const results = page.locator('#search-results');
    await expect(results.getByRole('link')).toHaveText(title);
    await expect(results.locator('em')).toHaveCount(0);
    await expect(results.getByText('1 of 1 shown')).toBeVisible();
  });
});
