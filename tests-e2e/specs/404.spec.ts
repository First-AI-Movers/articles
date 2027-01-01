import { test, expect } from '@playwright/test';

test.use({ serviceWorkers: 'block' });

test('nested 404 loads styles, searches the archive and opens Home and Topics', async ({ page }) => {
  const missing = '/articles/x/y/';
  await page.route(missing, route => route.fulfill({
    status: 404,
    contentType: 'text/html',
    path: 'site/404.html',
  }));

  await page.goto(missing);
  await expect(page.getByRole('heading', { name: '404' })).toBeVisible();
  await expect(page.locator('body')).toHaveCSS('display', 'flex');

  await page.getByRole('searchbox', { name: 'Search articles' }).fill('governance');
  const result = page.locator('#search-results .search-result a').first();
  await expect(result).toBeVisible();
  await expect(result).toHaveAttribute('href', /^\/articles\/[^/]+\/$/);

  await page.getByRole('link', { name: 'Home', exact: true }).click();
  await expect(page).toHaveURL('/');
  await expect(page.getByTestId('archive-stats-summary')).toBeVisible();

  await page.goto(missing);
  await page.getByRole('link', { name: 'Topics', exact: true }).click();
  await expect(page).toHaveURL('/topics/');
  await expect(page.getByRole('heading', { level: 1, name: 'All Topics' })).toBeVisible();
});
