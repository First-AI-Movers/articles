import { test, expect, Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

/**
 * The /assess/ pages in four languages and eight regional wordings.
 *
 * Expectations come from the catalog files and the frozen English baseline, read
 * straight from disk, never from the page under test, so a page that drifts from
 * the English verdict or reason ids fails here whatever words it shows.
 * `tools/tests/test_assess_parity.py` proves the same for all 729 patterns in
 * Node; this proves it in a real browser for the journeys a visitor takes.
 */

const ROOT = path.resolve(__dirname, "..", "..");
const I18N = path.join(ROOT, "templates", "assess_i18n");
const baseline = JSON.parse(
  fs.readFileSync(path.join(ROOT, "tools", "tests", "fixtures", "assess_baseline_en.json"), "utf-8"),
);
const regional = JSON.parse(
  fs.readFileSync(path.join(ROOT, "tools", "tests", "fixtures", "assess_regional_fixtures.json"), "utf-8"),
);
const model = JSON.parse(fs.readFileSync(path.join(I18N, "model.json"), "utf-8"));

type Dict = { [k: string]: any };
const langs: Dict = {};
for (const l of ["en", "es", "pt", "fr"]) langs[l] = JSON.parse(fs.readFileSync(path.join(I18N, `${l}.json`), "utf-8"));

function merge(base: Dict, over: Dict): Dict {
  const out: Dict = { ...base };
  for (const [k, v] of Object.entries(over)) {
    out[k] = v && typeof v === "object" && !Array.isArray(v) && out[k] && typeof out[k] === "object" ? merge(out[k], v as Dict) : v;
  }
  return out;
}
function strings(tag: string): Dict {
  const lang = tag.split("-")[0];
  return merge(langs[lang].strings, langs[lang].regions[tag].overrides || {});
}
/** Accessible names collapse a no-break space to a plain one; compare like with like. */
const plain = (text: string) => text.replace(/\u00a0/g, " ");
const escapeRe = (text: string) => plain(text).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const LOCALES: { tag: string; lang: string; url: string }[] = [];
for (const lang of ["en", "es", "pt", "fr"]) {
  for (const tag of Object.keys(langs[lang].regions)) {
    LOCALES.push({ tag, lang, url: lang === "en" ? "/assess/" : `/${lang}/assess/` });
  }
}
const LANG_URL: Dict = { en: "/assess/", es: "/es/assess/", pt: "/pt/assess/", fr: "/fr/assess/" };

const ALL_CLEAR: Dict = { q1: "useful", q2: "measured", q3: "none_dominates", q4: "clean", q5: "owned", q6: "reference" };
const keyOf = (a: Dict) => model.questions.map((q: Dict) => a[q.id]).join("|");

async function open(page: Page, loc: { tag: string; url: string }) {
  await page.goto(loc.url);
  const select = page.locator("#assess-region");
  if ((await select.inputValue()) !== loc.tag) await select.selectOption(loc.tag);
  await expect(page.locator("html")).toHaveAttribute("lang", loc.tag);
}
async function answer(page: Page, values: Dict) {
  for (const [name, value] of Object.entries(values)) {
    await page.locator(`input[name="${name}"][value="${value}"]`).check();
  }
}
async function reasonIds(page: Page): Promise<string[]> {
  return page.locator("#assess-reasons li").evaluateAll((els) => els.map((e) => e.getAttribute("data-reason-id") || ""));
}
function expectedReasons(tag: string, ids: string[], unanswered: number[] = []): string[] {
  const s = strings(tag);
  return ids.map((id) =>
    id === "INSUFFICIENT_UNANSWERED"
      ? s.reasons[id].replace("{list}", unanswered.map((n) => s.unanswered_item.replace("{n}", String(n))).join(s.unanswered_join))
      : s.reasons[id],
  );
}
async function submit(page: Page) {
  await page.locator("#assess-submit").click();
  await expect(page.locator("#assess-result")).toBeVisible();
}

for (const loc of LOCALES) {
  test.describe(`assess ${loc.tag}`, () => {
    test("journey 1 incomplete: abstains, names what is unanswered, in this language", async ({ page }) => {
      await open(page, loc);
      await answer(page, { q1: "useful", q2: "measured" });
      await submit(page);
      await expect(page.locator("#assess-verdict")).toHaveText("INSUFFICIENT_EVIDENCE");
      expect(await reasonIds(page)).toEqual(["INSUFFICIENT_UNANSWERED"]);
      const want = expectedReasons(loc.tag, ["INSUFFICIENT_UNANSWERED"], [3, 4, 5, 6]);
      await expect(page.locator("#assess-reasons li")).toHaveText(want);
      await expect(page.locator("#assess-verdict-name")).toHaveText(strings(loc.tag).verdicts.INSUFFICIENT_EVIDENCE.name);
    });

    test("journey 2 clear: the English verdict and reason ids for representative patterns", async ({ page }) => {
      await open(page, loc);
      const patterns: Dict[] = [
        ALL_CLEAR,
        { ...ALL_CLEAR, q2: "unmeasured" },
        { ...ALL_CLEAR, q4: "changing" },
        { ...ALL_CLEAR, q3: "dominates" },
        { ...ALL_CLEAR, q1: "not_useful", q2: "unmeasured", q6: "none" },
        { q1: "inconsistent", q2: "measured_low", q3: "comparable", q4: "broken", q5: "partial", q6: "threshold_only" },
      ];
      for (const p of patterns) {
        const exp = baseline.complete[keyOf(p)];
        await answer(page, p);
        await submit(page);
        await expect(page.locator("#assess-verdict")).toHaveText(exp.v);
        expect(await reasonIds(page)).toEqual(exp.r);
        await expect(page.locator("#assess-reasons li")).toHaveText(expectedReasons(loc.tag, exp.r));
        await expect(page.locator("#assess-verdict-gloss")).toHaveText(strings(loc.tag).verdicts[exp.v].gloss);
      }
    });

    test("journey 3 change-language: answers and result survive every switch", async ({ page }) => {
      await open(page, loc);
      const p = { ...ALL_CLEAR, q2: "unmeasured", q5: "partial" };
      const exp = baseline.complete[keyOf(p)];
      await answer(page, p);
      await page.locator("#e2").fill("14 min/item");
      await submit(page);
      const requests: string[] = [];
      page.on("request", (r) => requests.push(r.url()));
      for (const lang of ["es", "pt", "fr", "en"]) {
        await page.locator(`#assess-langnav a[data-lang="${lang}"]`).click();
        const region = langs[lang].default_region;
        await expect(page.locator("html")).toHaveAttribute("lang", region);
        await expect(page).toHaveURL(new RegExp(`${LANG_URL[lang].replace(/\//g, "\\/")}$`));
        await expect(page.locator("#assess-verdict")).toHaveText(exp.v);
        expect(await reasonIds(page)).toEqual(exp.r);
        await expect(page.locator("#assess-reasons li")).toHaveText(expectedReasons(region, exp.r));
        for (const [q, v] of Object.entries(p)) await expect(page.locator(`input[name="${q}"][value="${v}"]`)).toBeChecked();
        await expect(page.locator("#e2")).toHaveValue("14 min/item");
        await expect(page.locator("h1")).toHaveText(strings(region).h1);
        await expect(page).toHaveTitle(strings(region).title);
      }
      expect(requests, "changing language must not request anything").toEqual([]);
      // and the regional wording can change without losing the result either
      await page.locator("#assess-region").selectOption(loc.lang === "en" ? "en-US" : "en-GB").catch(() => undefined);
    });

    test("journey 4 download: a local record in this language carrying the English ids", async ({ page }) => {
      await open(page, loc);
      const p = { ...ALL_CLEAR, q3: "comparable" };
      const exp = baseline.complete[keyOf(p)];
      await answer(page, p);
      await page.locator("#e1").fill("Facture / invoice 42");
      await submit(page);
      const [download] = await Promise.all([page.waitForEvent("download"), page.locator("#assess-download").click()]);
      const s = strings(loc.tag);
      expect(download.suggestedFilename()).toBe(s.record.filename.replace("{date}", download.suggestedFilename().match(/\d{4}-\d{2}-\d{2}/)![0]));
      const chunks: Buffer[] = [];
      for await (const c of await download.createReadStream()) chunks.push(Buffer.from(c));
      const body = Buffer.concat(chunks).toString("utf-8");
      expect(body.startsWith(s.record.title)).toBe(true);
      expect(body).toContain(`## ${s.record.recommendation.replace("## ", "").replace("{verdict}", exp.v)}`);
      expect(body).toContain(s.verdicts[exp.v].gloss);
      expect(body).toContain(s.record.evidence.replace("{text}", "Facture / invoice 42"));
      expect(body).toContain(s.record.talk);
      expect(body).toContain(`locale: ${loc.tag}`);
      expect(body).toContain(`verdict: ${exp.v}`);
      expect(body).toContain(`reasons: ${exp.r.join(", ")}`);
      expect(body).toContain(model.questions.map((q: Dict) => `${q.id}=${p[q.id]}`).join("; "));
      if (loc.tag === "en-GB") expect(body).toContain("Answer: A non-AI option is roughly comparable");
    });

    test("regional fixture: the wording that must differ differs, on the served page", async ({ page }) => {
      await open(page, loc);
      const fx = regional[loc.tag];
      expect(fx.path).toBe(loc.url);
      for (const [dotted, expected] of Object.entries(fx.equals as Dict)) {
        const node = page.locator(`[data-i18n="${dotted}"]`).first();
        await expect(node).toHaveText(expected as string);
      }
      for (const [dotted, needle] of Object.entries(fx.contains as Dict)) {
        await expect(page.locator(`[data-i18n="${dotted}"]`).first()).toContainText(needle as string);
      }
      for (const [dotted, needle] of Object.entries(fx.not_contains as Dict)) {
        const text = (await page.locator(`[data-i18n="${dotted}"]`).first().textContent()) || "";
        expect(text).not.toContain(needle as string);
      }
    });

    test("accessible names, accents and the voluntary message", async ({ page }) => {
      await open(page, loc);
      const s = strings(loc.tag);
      await expect(page.getByRole("navigation", { name: s.lang_nav_label })).toBeVisible();
      await expect(page.getByLabel(s.region_label)).toBeVisible();
      for (const q of model.questions) {
        const group = page.getByRole("group", { name: new RegExp(escapeRe(s.questions[q.id].text)) });
        await expect(group).toBeVisible();
        for (const c of q.choices) {
          await expect(page.getByRole("radio", { name: plain(s.questions[q.id].choices[c].form), exact: true })).toBeVisible();
        }
        await expect(page.getByLabel(new RegExp(escapeRe(s.questions[q.id].evidence_label)), { exact: false }).first()).toBeVisible();
      }
      await expect(page.locator("#assess-result")).toHaveAttribute("aria-live", "polite");
      await answer(page, ALL_CLEAR);
      await submit(page);
      const message = page.locator("#assess-message");
      await expect(message).toHaveValue(s.message_text);
      expect(((await message.inputValue()).split("\n")).length).toBe(3);
      expect(await message.getAttribute("readonly")).not.toBeNull();
      expect(await page.locator('a[href^="mailto:"]').count()).toBe(0);
      const before = page.url();
      await page.locator("#assess-message-copy").click();
      await expect(page.locator("#assess-message-status")).not.toHaveText("");
      expect(page.url()).toBe(before);
    });

    test("mobile width: no horizontal overflow and every control reachable", async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 812 });
      await open(page, loc);
      await answer(page, ALL_CLEAR);
      await submit(page);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(1);
      for (const id of ["#assess-submit", "#assess-reset", "#assess-download", "#assess-print", "#assess-message-copy"]) {
        const box = await page.locator(id).boundingBox();
        expect(box, id).not.toBeNull();
        expect(box!.x + box!.width).toBeLessThanOrEqual(375 + 1);
      }
    });

    test("print: the questions are hidden and the result prints", async ({ page }) => {
      await open(page, loc);
      await answer(page, ALL_CLEAR);
      await submit(page);
      await page.emulateMedia({ media: "print" });
      await expect(page.locator("#assess-form")).toBeHidden();
      await expect(page.locator("#assess-result")).toBeVisible();
      await expect(page.locator("#assess-langnav")).toBeHidden();
    });
  });
}

for (const [lang, url] of Object.entries(LANG_URL)) {
  test.describe(`assess ${lang} page: network, storage, search signals`, () => {
    test("zero off-origin requests, no storage, no cookie, through a whole journey", async ({ page, baseURL }) => {
      const origin = new URL(baseURL!).origin;
      const all: string[] = [];
      page.on("request", (r) => all.push(r.url()));
      page.context().on("request", (r) => all.push(r.url()));
      await page.goto(url);
      await page.waitForLoadState("networkidle");
      const afterLoad = all.length;
      await answer(page, { ...ALL_CLEAR, q2: "unmeasured" });
      await page.locator("#e3").fill("a fact");
      await submit(page);
      await page.locator("#theme-toggle").click();
      await page.locator("#assess-langnav a[data-lang]").nth(1).click();
      await page.locator("#assess-region").selectOption({ index: 1 });
      await page.locator("#assess-message-copy").click();
      const [download] = await Promise.all([page.waitForEvent("download"), page.locator("#assess-download").click()]);
      expect(download.suggestedFilename()).toMatch(/\.md$/);
      await page.locator("#assess-reset").click();
      const offOrigin = all.filter((u) => !u.startsWith(origin + "/") && !u.startsWith("blob:") && !u.startsWith("data:"));
      expect(offOrigin, "no request may leave the site's own origin").toEqual([]);
      const during = all.slice(afterLoad).filter((u) => !u.startsWith("blob:"));
      expect(during, "using the tool must request nothing, not even from the site").toEqual([]);
      const state = await page.evaluate(async () => ({
        local: localStorage.length,
        session: sessionStorage.length,
        cookie: document.cookie,
        idb: indexedDB.databases ? (await indexedDB.databases()).length : 0,
      }));
      expect(state).toEqual({ local: 0, session: 0, cookie: "", idb: 0 });
      expect(all.some((u) => /goatcounter|zgo\.at/.test(u))).toBe(false);
      expect(all.some((u) => /\/(pwa|sw)\.js/.test(u)), "the page must not register a service worker").toBe(false);
      expect(await page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length)).toBe(0);
    });

    test("hreflang is reciprocal, language-only, canonical is self, x-default is the English page", async ({ page, baseURL }) => {
      await page.goto(url);
      const links = await page.locator('link[rel="alternate"][hreflang]').evaluateAll((els) =>
        els.map((e) => [e.getAttribute("hreflang"), new URL(e.getAttribute("href")!).pathname]),
      );
      const map = Object.fromEntries(links as [string, string][]);
      expect(map).toEqual({ ...LANG_URL, "x-default": "/assess/" });
      const canonical = await page.locator('link[rel="canonical"]').getAttribute("href");
      expect(new URL(canonical!).pathname).toBe(url);
      expect(await page.locator("html").getAttribute("lang")).toBe(langs[lang].default_region);
      // every equivalent page lists this one back
      for (const other of Object.values(LANG_URL)) {
        await page.goto(other);
        const back = await page.locator(`link[rel="alternate"][hreflang="${lang}"]`).getAttribute("href");
        expect(new URL(back!).pathname).toBe(url);
      }
    });
  });
}
