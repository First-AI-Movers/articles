import { test, expect, Page } from '@playwright/test';

/**
 * The content security policy in templates/partials/page_policy.html.j2 must not
 * block anything the site uses. Every page kind is opened and used, and any
 * violation the browser reports fails the test.
 */
async function recordViolations(page: Page): Promise<string[]> {
  const seen: string[] = [];
  await page.exposeFunction('__policyViolation', (v: string) => { seen.push(v); });
  await page.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (e) => {
      (window as any).__policyViolation(`${e.effectiveDirective} ${e.blockedURI}`);
    });
  });
  return seen;
}

const ARTICLE = '/articles/before-you-automate-a-workflow-7-questions/';

for (const path of ['/', ARTICLE, '/topics/', '/topics/ai-strategy/', '/about/', '/ask/', '/assess/', '/demos/', '/404.html']) {
  test(`${path} carries both policies and breaks none in light or dark mode`, async ({ page }) => {
    const seen = await recordViolations(page);
    await page.goto(path);
    await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content', 'strict-origin-when-cross-origin');
    const policy = page.locator('meta[http-equiv="Content-Security-Policy"]');
    await expect(policy).toHaveCount(1);
    if (path === '/assess/') expect(await policy.getAttribute('content')).not.toContain('https:');
    const before = await page.locator('html').getAttribute('data-theme');
    await page.locator('#theme-toggle').click();
    await expect(page.locator('html')).not.toHaveAttribute('data-theme', before!);
    await page.waitForLoadState('load');
    expect(seen).toEqual([]);
  });
}

test('search and Ask work under the policy', async ({ page }) => {
  const seen = await recordViolations(page);
  await page.route('https://articles-api.firstaimovers.com/**', (r) =>
    r.fulfill({ status: 503, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: '{}' }));
  await page.goto('/');
  await page.getByRole('searchbox', { name: /Search articles/i }).fill('governance');
  await expect(page.locator('#search-results .search-result').first()).toBeVisible();

  await page.goto('/ask/');
  const request = page.waitForRequest('https://articles-api.firstaimovers.com/**');
  await page.locator('#ask-question').fill('How should SMEs approach AI governance?');
  await page.locator('#ask-submit').click();
  await request;
  expect(seen).toEqual([]);
});

test('the policy is enforced: an unlisted script host is blocked', async ({ page }) => {
  const seen = await recordViolations(page);
  await page.goto('/');
  await page.evaluate(() => {
    const s = document.createElement('script');
    s.src = 'https://example.com/x.js';
    document.head.appendChild(s);
  });
  await expect.poll(() => seen.join()).toContain('script-src-elem https://example.com/x.js');
});

test('an article shows its own pictures and no picture from another host', async ({ page }) => {
  const seen = await recordViolations(page);
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
  await page.route(/medium\.com/, (r) => r.fulfill({ status: 200, contentType: 'image/png', body: png }));
  await page.goto('/articles/perplexity-labs-2025-review-guide-tips-47c1d5fbef31/');
  const pictures = page.locator('.article-body img');
  expect(await pictures.count()).toBeGreaterThan(1);
  await pictures.evaluateAll((all) => all.forEach((i) => { (i as HTMLImageElement).loading = 'eager'; }));
  await expect.poll(() => pictures.evaluateAll((all) => all.every((i) => (i as HTMLImageElement).naturalWidth > 0))).toBe(true);
  expect(seen).toEqual([]);

  await page.evaluate(() => { new Image().src = 'https://example.com/x.png'; });
  await expect.poll(() => seen.join()).toContain('img-src https://example.com/x.png');
});
