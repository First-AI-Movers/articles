import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

test.describe('Article page', () => {
  test('imported article restores headings, emphasis, lists and navigation', async ({ page }) => {
    await page.goto('/articles/what-workers-really-want-from-ai-stanfords-2025-study-costa-dkq9e/');
    const body = page.locator('.article-body');
    const heading = body.getByRole('heading', { name: /What Does Stanford.*Worker Preferences/ });
    await expect(heading).toBeVisible();
    await expect(body.locator('strong').first()).toHaveText('TL;DR:');
    await expect(body.locator('ul li').first()).toContainText('Only 1.9%');
    const link = page.locator('nav.toc').getByRole('link', { name: /What Does Stanford.*Worker Preferences/ });
    await expect(link).toHaveAttribute('href', '#' + await heading.getAttribute('id'));

    const prose = await body.evaluate(element => {
      const copy = element.cloneNode(true) as HTMLElement;
      copy.querySelectorAll('pre, code').forEach(node => node.remove());
      return copy.textContent || '';
    });
    expect(prose).not.toMatch(/\*\*[^*\n]+\*\*|^\s*#+\s/m);
  });

  test('built article bodies have no empty links', async ({ page }) => {
    const site = path.resolve(__dirname, '../..', 'site');
    const files = fs.readdirSync(site, { recursive: true })
      .filter(file => /^(?:[^/]+\/)?articles\/[^/]+\/index\.html$/.test(file.split(path.sep).join('/')));
    expect(files.length).toBeGreaterThan(0);

    // Parse in batches without loading scripts or remote images.
    for (let i = 0; i < files.length; i += 25) {
      const batch = files.slice(i, i + 25).map(file => ({
        file, html: fs.readFileSync(path.join(site, file), 'utf8'),
      }));
      const failures = await page.evaluate(pages => pages.filter(({ html }) => {
        const template = document.createElement('template');
        template.innerHTML = html;
        const body = template.content.querySelector('.article-body');
        return !body || Array.from(body.querySelectorAll('a[href]')).some(link =>
          !link.textContent?.trim() && !link.querySelector('img, picture, svg') &&
          !['aria-label', 'aria-labelledby', 'title'].some(name => link.getAttribute(name)?.trim())
        );
      }).map(({ file }) => file), batch);
      expect(failures).toEqual([]);
    }
  });

  test('a linked article picture remains clickable', async ({ page }) => {
    await page.goto('/articles/lifelong-learning-2026-ai-growth-mindset/');
    await expect(page.locator('.article-body a[href] img').first()).toBeAttached();
  });

  test('dynamically discovered article has correct archive semantics', async ({ page }) => {
    // Navigate to a stable topic page and click the first article card.
    // This avoids hardcoding a slug that could change.
    await page.goto('/topics/ai-strategy/');
    const firstArticleLink = page.locator('article h3 a').first();
    await expect(firstArticleLink).toBeVisible();

    // Capture the article title before navigating
    const articleTitle = await firstArticleLink.textContent() || '';
    await firstArticleLink.click();

    // Wait for navigation to article page
    await page.waitForURL(/\/articles\//);

    // robots: noindex, follow
    const robots = page.locator('meta[name="robots"]');
    await expect(robots).toHaveAttribute('content', /noindex/);
    await expect(robots).toHaveAttribute('content', /follow/);

    // Canonical points away from archive (not articles.firstaimovers.com)
    const canonical = page.locator('link[rel="canonical"]');
    const canonicalHref = await canonical.getAttribute('href');
    expect(canonicalHref).toBeTruthy();
    expect(canonicalHref).not.toMatch(/articles\.firstaimovers\.com/);

    // Breadcrumb
    const breadcrumb = page.getByRole('navigation', { name: 'Breadcrumb' });
    await expect(breadcrumb).toBeVisible();
    await expect(breadcrumb).toContainText('Home');

    // Article heading matches link text
    const h1 = page.getByRole('heading', { level: 1 });
    await expect(h1).toContainText(articleTitle.trim());

    // Reading time chip
    const meta = page.locator('.article-header .meta');
    await expect(meta).toContainText(/min read/);

    // Related articles section
    const related = page.locator('.related-articles');
    await expect(related).toBeVisible();

    // Explore-all topic link
    const exploreLink = page.locator('.explore-topic a');
    await expect(exploreLink).toBeVisible();
    await expect(exploreLink).toContainText(/Explore all/);
  });

  test('TOC displays the heading ampersand and keeps its anchor', async ({ page }) => {
    await page.goto('/articles/ai-land-grab-openai-gpt-oss-2025-ef759edfe808/');
    const toc = page.locator('nav.toc');
    await expect(toc.locator('a[href="#government-defense-200-billion-market"]'))
      .toHaveText('Government & Defense ($200+ Billion Market)');
    await expect(toc).not.toContainText(/&amp;|&#/);
  });

  test('article with TOC has working TOC links', async ({ page }) => {
    // Navigate to a topic known to have articles with TOC
    await page.goto('/topics/ai-strategy/');
    const firstArticleLink = page.locator('article h3 a').first();
    await firstArticleLink.click();
    await page.waitForURL(/\/articles\//);

    const toc = page.locator('nav.toc');
    if (await toc.isVisible().catch(() => false)) {
      const tocLinks = toc.locator('a');
      await expect(tocLinks.first()).toBeVisible();

      // Verify at least one TOC link targets an in-page anchor
      const href = await tocLinks.first().getAttribute('href');
      expect(href).toMatch(/^#/);
    } else {
      // If no TOC, the test is still valid — just note it
      test.info().annotations.push({ type: 'info', description: 'Article has no TOC (fewer than 2 headings)' });
    }
  });
});

test('converted article links keep their verified destinations', async ({ page }) => {
  const cases = [
    ['5e5aef1cb8e8', 'https://medium.com/media/c7880af3791493e08ada63eb92a7d9f0/href'],
    ['5e5aef1cb8e8', 'https://medium.com/media/b75b254ef88d4086539142c261c70603/href'],
    ['agent-experience-ai-cx-google-2025-712bf107bfac', 'http://insights.firstaimovers.com'],
    ['unlock-enterprise-ai-5-imperatives-success-2025-8b192a141f35',
      'https://www.linkedin.com/posts/keith-king-03a172128_gartner-forecasts-644b-gen-ai-spend-in-2025-activity-7315345956940455936-VVz8'],
    ['microsofts-majorana-1-rewriting-the-quantum-computing-playbook-for-the-enterprise-era-fa2d8d89a011',
      'https://www.investing.com/news/stock-market-news/microsoft-unveils-majorana-1-quantum-chip-93CH-3877955'],
  ];
  for (const [slug, target] of cases) {
    await page.goto(`/articles/${slug}/`);
    const body = page.locator('.article-body');
    if (slug === '5e5aef1cb8e8') {
      await expect(body.locator('h3').filter({ hasText: 'Did OpenAI Just Launch' })).toBeVisible();
      await expect(body.locator('strong').filter({ hasText: 'decidedly technical' })).toBeVisible();
    }
    const hrefs = await body.locator('a[href]').evaluateAll(links => links.map(a => a.getAttribute('href')));
    expect(hrefs.filter(href => /[\[\]<\s]/.test(href || '')), slug).toEqual([]);
    const matches = body.locator(`a[href="${target}"]`);
    if (slug.startsWith('unlock-')) {
      await expect(matches.filter({ hasText: /^year$/ })).toHaveCount(1);
    } else if (slug.startsWith('microsofts-')) {
      await expect(matches.filter({ hasText: /^9$/ })).toHaveCount(7);
    } else {
      await expect(matches).toHaveCount(1);
    }
  }
});
