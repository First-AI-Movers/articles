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
    await page.waitForTimeout(400);
    release();
    await expect(page.locator('#search-results .search-result').first()).toBeVisible({ timeout: 5000 });
  });
});
