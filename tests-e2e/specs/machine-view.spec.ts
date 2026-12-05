import { test, expect, Page } from '@playwright/test';

async function openFirstArticle(page: Page) {
  await page.goto('/topics/ai-strategy/');
  await page.locator('article h3 a').first().click();
  await page.waitForURL(/\/articles\//);
}

test.describe('Human / Machine view control', () => {
  test('control is a labelled group with two buttons, Human pressed by default', async ({ page }) => {
    await openFirstArticle(page);
    const group = page.getByRole('group', { name: 'Page view' });
    await expect(group).toBeVisible();
    const human = group.getByRole('button', { name: 'Human' });
    const machine = group.getByRole('button', { name: 'Machine' });
    await expect(human).toHaveAttribute('aria-pressed', 'true');
    await expect(machine).toHaveAttribute('aria-pressed', 'false');
    await expect(page.locator('#machine-view')).toBeHidden();
    await expect(page.locator('.article-body')).toBeVisible();
  });

  test('Machine shows the sidecar Markdown and hides the article body, Human restores it', async ({ page }) => {
    await openFirstArticle(page);
    const url = page.url();
    await page.getByRole('button', { name: 'Machine' }).click();
    await expect(page.getByRole('button', { name: 'Machine' })).toHaveAttribute('aria-pressed', 'true');
    const panel = page.locator('#machine-view');
    await expect(panel).toBeVisible();
    const text = page.locator('#machine-view-text');
    await expect(text).toContainText('canonical_url:');
    await expect(text).toContainText('markdown_url:');
    await expect(page.locator('.article-body')).toBeHidden();
    expect(page.url()).toContain('#machine-view');

    // The shown text is the sidecar the site serves.
    const sidecarHref = await panel.getByRole('link', { name: 'Open .md' }).getAttribute('href');
    const served = await (await page.request.get(new URL(sidecarHref!).pathname)).text();
    expect((await text.textContent())!.trim()).toBe(served.trim());

    await page.getByRole('button', { name: 'Human' }).click();
    await expect(panel).toBeHidden();
    await expect(page.locator('.article-body')).toBeVisible();
    expect(page.url().startsWith(url.split('#')[0])).toBe(true);
    expect(page.url()).not.toContain('#machine-view');
  });

  test('the view buttons are reachable and operable by keyboard', async ({ page }) => {
    await openFirstArticle(page);
    const machine = page.getByRole('button', { name: 'Machine' });
    await machine.focus();
    await expect(machine).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.locator('#machine-view')).toBeVisible();
    await expect(machine).toHaveAttribute('aria-pressed', 'true');
    const human = page.getByRole('button', { name: 'Human' });
    await human.focus();
    await page.keyboard.press('Space');
    await expect(page.locator('#machine-view')).toBeHidden();
  });

  test('Machine view exposes Copy Markdown, Open .md, a polite status region and a focusable text block', async ({ page }) => {
    await openFirstArticle(page);
    await page.getByRole('button', { name: 'Machine' }).click();
    await expect(page.getByRole('button', { name: 'Copy Markdown' })).toBeVisible();
    const open = page.locator('#machine-view').getByRole('link', { name: 'Open .md' });
    await expect(open).toHaveAttribute('href', /\/articles\/.+\/index\.md$/);
    await expect(page.locator('#machine-view-status')).toHaveAttribute('role', 'status');
    await expect(page.locator('#machine-view-text')).toHaveAttribute('tabindex', '0');
  });

  test('#machine-view in the URL opens the Machine view directly', async ({ page }) => {
    await openFirstArticle(page);
    await page.goto(page.url().split('#')[0] + '#machine-view');
    await expect(page.locator('#machine-view')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Machine' })).toHaveAttribute('aria-pressed', 'true');
  });

  test('page keeps one h1, the canonical link and the markdown alternate in Machine view', async ({ page }) => {
    await openFirstArticle(page);
    await page.getByRole('button', { name: 'Machine' }).click();
    await expect(page.locator('h1')).toHaveCount(1);
    await expect(page.locator('link[rel="canonical"]')).toHaveCount(1);
    await expect(page.locator('link[rel="alternate"][type="text/markdown"]')).toHaveCount(1);
  });

  test('no horizontal overflow in Machine view at mobile width', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await openFirstArticle(page);
    await page.getByRole('button', { name: 'Machine' }).click();
    await expect(page.locator('#machine-view-text')).toContainText('canonical_url:');
    const [bodyWidth, viewportWidth] = await page.evaluate(() => [document.body.scrollWidth, window.innerWidth]);
    expect(bodyWidth).toBeLessThanOrEqual(viewportWidth + 1);
  });
});

test.describe('Machine view on a translated page', () => {
  test('shows the translation\'s own Markdown, in its language, naming the English original', async ({ page }) => {
    const index = await (await page.request.get('/index.json')).json();
    const entries = Array.isArray(index) ? index : index.articles;
    const article = entries.find((a: any) => a.translations && Object.keys(a.translations).length > 0);
    expect(article, 'the archive has at least one translated article').toBeTruthy();
    const lang = Object.keys(article.translations)[0];
    const path = `/${lang}/articles/${article.slug}/`;

    await page.goto(path);
    await expect(page.locator('link[rel="alternate"][type="text/markdown"]'))
      .toHaveAttribute('href', new RegExp(`${path}index\\.md$`));
    await page.getByRole('button', { name: 'Machine' }).click();
    const text = page.locator('#machine-view-text');
    await expect(text).toContainText(`language: "${lang}"`);
    await expect(text).toContainText('translation_of:');
    await expect(text).toContainText(`original_markdown_url: "`);
    await expect(page.locator('.article-body')).toBeHidden();

    const served = await page.request.get(`${path}index.md`);
    expect(served.status()).toBe(200);
    expect((await text.textContent())!.trim()).toBe((await served.text()).trim());
  });
});
