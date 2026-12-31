import { archive } from "./archive.js";
import type { ArticleRecord } from "./archive.js";
import { themesOf } from "./themes.js";
import { concepts, isInField, isSubject } from "./words.js";

export interface AskRequest {
  question: string;
  limit: number;
}

interface RawAskRequest {
  question: string;
  limit?: number;
}

export interface Citation {
  title: string;
  slug: string;
  local_url: string;
  canonical_url: string;
  published_date: string;
  passage: string;
  score: number;
}

/**
 * - "extractive": the answer is quoted from the matched articles' own public
 *   summaries, with no model call. This is the default.
 * - "abstained": nothing in the archive supports the question; no citations.
 * - "model": the opt-in Workers AI path (only when ASK_MODEL_ENABLED is "true").
 */
export type AskMode = "extractive" | "abstained" | "model";

export interface AskResponse {
  answer: string;
  citations: Citation[];
  mode: AskMode;
}

const MAX_QUESTION_LEN = 500;
const MIN_QUESTION_LEN = 3;
const DEFAULT_LIMIT = 5;
const MAX_LIMIT = 8;
const MAX_EXCERPT_CHARS = 800;
const MAX_PASSAGE_CHARS = 400;
const MAX_CONTEXT_ARTICLES = 5;
/** An article supports the question when it holds at least this share of the question's
 *  concepts, each weighted by how rare it is in the archive. A word no article uses
 *  ("sourdough") weighs most, so an off-topic question cannot pass on its common words. */
const MIN_COVERAGE = 0.5;
/** A question without AI or one of the archive's tools in it is often about something else. */
const MIN_COVERAGE_OFF_FIELD = 0.75;
/** Beside the articles of an everyday theme, only a close match is worth a place. */
const MIN_COVERAGE_BESIDE_THEME = 0.7;
/** At most this many articles from everyday themes. */
const MAX_THEME_ARTICLES = 4;
/** A question that names one of these is about it: articles with the name in their title come first. */
const PRODUCT =
  /\b(?:claude code|claude cowork|copilot studio|copilot|codex|cursor|n8n|zapier|make\.com|lindy|perplexity|gemini|mistral|deepseek|grok|lovable|power automate|notebooklm)\b/i;
/** Sources scoring below this share of the best one are left out. */
const MIN_SHARE_OF_BEST = 0.5;
/** A question with two or more concepts needs at least two of them in an article. */
const MIN_HITS = 2;
/** Nearly every article is for small companies, so that word says nothing about support. */
const CONTEXT_CONCEPT = "sme";
const TITLE_WEIGHT = 3;
const TOPIC_WEIGHT = 2;

export const ABSTAIN_ANSWER =
  "Not found in the archive. No article supports an answer to that question. " +
  "Try rephrasing it, or browse the topic hubs at /topics/.";

function validateBody(body: unknown): { ok: false; error: string } | { ok: true; data: AskRequest } {
  if (typeof body !== "object" || body === null) {
    return { ok: false, error: "Request body must be a JSON object" };
  }
  const b = body as RawAskRequest;

  if (typeof b.question !== "string") {
    return { ok: false, error: "Field 'question' is required and must be a string" };
  }

  const question = b.question.trim();
  if (question.length < MIN_QUESTION_LEN) {
    return { ok: false, error: `Question must be at least ${MIN_QUESTION_LEN} characters` };
  }
  if (question.length > MAX_QUESTION_LEN) {
    return { ok: false, error: `Question must not exceed ${MAX_QUESTION_LEN} characters` };
  }

  let limit = DEFAULT_LIMIT;
  if (b.limit !== undefined) {
    if (typeof b.limit !== "number" || !Number.isFinite(b.limit)) {
      return { ok: false, error: "Field 'limit' must be a number" };
    }
    limit = Math.min(Math.max(1, Math.floor(b.limit)), MAX_LIMIT);
  }

  return { ok: true, data: { question, limit } };
}

interface IndexedArticle {
  article: ArticleRecord;
  title: Set<string>;
  topics: Set<string>;
  all: Set<string>;
}

function indexArticle(article: ArticleRecord): IndexedArticle {
  const title = concepts(article.title);
  const topics = concepts(article.topics.join(" . "));
  const text = concepts(`${article.summary} . ${article.excerpt}`);
  return { article, title, topics, all: new Set([...title, ...topics, ...text]) };
}

// Built once when the Worker starts, as the topic list is.
const INDEX = archive.articles.map(indexArticle);
const ARTICLES_WITH = new Map<string, number>();
for (const { all } of INDEX) {
  for (const c of all) ARTICLES_WITH.set(c, (ARTICLES_WITH.get(c) ?? 0) + 1);
}

function rarity(concept: string): number {
  return Math.log((INDEX.length + 1) / ((ARTICLES_WITH.get(concept) ?? 0) + 0.5));
}

interface Match {
  article: ArticleRecord;
  score: number;
}

/** Articles that hold enough of the question's words, best first. */
function wordMatches(question: string, index: IndexedArticle[], minCoverage: number): Match[] {
  const asked = [...concepts(question)].filter((c) => c !== CONTEXT_CONCEPT);
  if (asked.length === 0) return [];
  // Without AI or a tool's name, and only with words like "train" and "start", it is about anything.
  if (!isInField(question) && !asked.some(isSubject)) return [];
  const weights = new Map(asked.map((c) => [c, rarity(c)]));
  const total = asked.reduce((sum, c) => sum + weights.get(c)!, 0);

  const found: Match[] = [];
  for (const { article, title, topics, all } of index) {
    const hits = asked.filter((c) => all.has(c));
    if (hits.length < Math.min(asked.length, MIN_HITS)) continue;
    if (hits.reduce((sum, c) => sum + weights.get(c)!, 0) / total < minCoverage) continue;
    // An article that only mentions the words in passing is not about them.
    const about = hits.filter((c) => title.has(c) || topics.has(c)).length;
    if (about < Math.min(asked.length, MIN_HITS)) continue;
    const score = hits.reduce(
      (sum, c) =>
        sum + weights.get(c)! * (1 + (title.has(c) ? TITLE_WEIGHT : 0) + (topics.has(c) ? TOPIC_WEIGHT : 0)),
      0
    );
    found.push({ article, score: Math.round(score * 100) / 100 });
  }
  found.sort((a, b) => b.score - a.score);
  return found.filter(({ score }) => score >= found[0].score * MIN_SHARE_OF_BEST);
}

/** One article of each theme in turn, so that a question with two themes gets both. */
function themeArticles(question: string, index: IndexedArticle[]): Match[] {
  const lists = themesOf(question, isInField(question)).map((t) => t.articles);
  const slugs = new Set<string>();
  for (let place = 0; place < Math.max(0, ...lists.map((l) => l.length)); place++) {
    for (const list of lists) if (list[place]) slugs.add(list[place]);
  }
  const bySlug = new Map(index.map(({ article }) => [article.slug, article]));
  return [...slugs]
    .flatMap((slug) => bySlug.get(slug) ?? [])
    .slice(0, MAX_THEME_ARTICLES)
    .map((article, place) => ({ article, score: MAX_THEME_ARTICLES - place }));
}

/**
 * The articles that support the question, best first. Empty means abstain. An everyday
 * question gets the articles chosen by hand for its theme (themes.ts); any other question
 * gets the articles that hold enough of its words in title, topics, summary or opening text.
 */
export function supportingArticles(question: string, index: IndexedArticle[] = INDEX): Match[] {
  const themed = themeArticles(question, index);
  const enough = isInField(question) ? MIN_COVERAGE : MIN_COVERAGE_OFF_FIELD;
  const matches = wordMatches(question, index, themed.length > 0 ? MIN_COVERAGE_BESIDE_THEME : enough);
  const product = PRODUCT.exec(question)?.[0].toLowerCase();
  const isNamed = ({ article }: Match) => product !== undefined && article.title.toLowerCase().includes(product);
  const seen = new Set<string>();
  return [...matches.filter(isNamed), ...themed, ...matches.filter((m) => !isNamed(m))].filter(
    ({ article }) => !seen.has(article.slug) && seen.add(article.slug)
  );
}

/**
 * The article's own words with markdown syntax removed. Most archive records
 * (649 of 942 on 2026-11-13) have no summary, so the passage falls back to the
 * excerpt, which is the article's opening markdown: `# Title ## Section`,
 * sometimes escaped as `\# Title`. Remove the markup, never the words.
 */
export function plainPassageText(text: string): string {
  return text
    .replace(/\\([\\`*_{}\[\]()#+\-.!>|~])/g, "$1") // markdown escapes: \# -> #
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1") // [text](url) and images -> text
    .replace(/(^|\s)#{1,6}(?=\s)/g, "$1") // heading markers
    .replace(/(^|\s)>(?=\s)/g, "$1") // blockquote markers
    .replace(/(\*\*|__|`)/g, "") // bold and inline code
    .replace(/\s+/g, " ")
    .trim();
}

function passageFor(article: ArticleRecord): string {
  const text = plainPassageText(article.summary || article.excerpt || "");
  if (text.length <= MAX_PASSAGE_CHARS) return text;
  return text.slice(0, MAX_PASSAGE_CHARS).replace(/\s+\S*$/, "") + "…";
}

function toCitations(results: ReturnType<typeof supportingArticles>): Citation[] {
  return results.map(({ article, score }) => ({
    title: article.title,
    slug: article.slug,
    local_url: article.local_url,
    canonical_url: article.canonical_url,
    published_date: article.published_date,
    passage: passageFor(article),
    score,
  }));
}

/** Compose an answer only from the cited articles' own words. */
function extractiveAnswer(citations: Citation[]): string {
  const parts = [
    "From the archive (quoted from each article's own summary or opening text; no AI model wrote this answer):",
  ];
  for (const c of citations) {
    parts.push(`"${c.title}" (${c.published_date}): ${c.passage}`);
  }
  return parts.join("\n\n");
}

function buildContext(citations: Citation[]): string {
  const parts: string[] = [];
  for (const c of citations.slice(0, MAX_CONTEXT_ARTICLES)) {
    parts.push(
      `---\nTitle: ${c.title}\nDate: ${c.published_date}\nURL: ${c.local_url}\nExcerpt: ${c.passage.slice(0, MAX_EXCERPT_CHARS)}\n---`
    );
  }
  return parts.join("\n");
}

function buildPrompt(question: string, context: string): string {
  return (
    `You are a helpful research assistant for the First AI Movers article archive. ` +
    `Answer the user's question using ONLY the provided archive excerpts below. ` +
    `If the context is insufficient to answer confidently, say so clearly. ` +
    `Always cite the source articles by title. ` +
    `Do not invent facts, dates, URLs, or claims. ` +
    `Do not mention that you are an AI or that you have limited context.\n\n` +
    `Archive excerpts:\n${context}\n\n` +
    `User question: ${question}\n\n` +
    `Answer:`
  );
}

type AiBinding = { run: (model: string, inputs: unknown) => Promise<{ response?: string }> };

async function generateAnswer(
  question: string,
  citations: Citation[],
  env: Record<string, unknown>
): Promise<{ answer: string; mode: AskMode }> {
  if (citations.length === 0) {
    return { answer: ABSTAIN_ANSWER, mode: "abstained" };
  }

  const extractive = { answer: extractiveAnswer(citations), mode: "extractive" as const };

  // The model path is opt-in only. A present AI binding is never called
  // unless ASK_MODEL_ENABLED is exactly "true".
  const aiBinding = env.AI as AiBinding | undefined;
  if (env.ASK_MODEL_ENABLED !== "true" || !aiBinding) {
    return extractive;
  }

  try {
    const response = await aiBinding.run("@cf/meta/llama-3.1-8b-instruct", {
      prompt: buildPrompt(question, buildContext(citations)),
      max_tokens: 512,
    });
    const answer = response.response?.trim() || "";
    return answer ? { answer, mode: "model" } : extractive;
  } catch (e) {
    // Log the failure class only; never the question.
    const err = e instanceof Error ? e.name : "unknown";
    console.warn(`[ask] AI generation failed (${err}); returned the extractive answer`);
    return extractive;
  }
}

export async function handleAsk(
  request: Request,
  env: Record<string, unknown>
): Promise<Response> {
  if (request.method !== "POST") {
    return new Response(
      JSON.stringify({ error: "Method not allowed. Use POST." }),
      { status: 405, headers: { "Content-Type": "application/json" } }
    );
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return new Response(
      JSON.stringify({ error: "Invalid JSON body" }),
      { status: 400, headers: { "Content-Type": "application/json" } }
    );
  }

  const validated = validateBody(body);
  if (!validated.ok) {
    return new Response(
      JSON.stringify({ error: validated.error }),
      { status: 400, headers: { "Content-Type": "application/json" } }
    );
  }

  const { question, limit } = validated.data;

  try {
    const citations = toCitations(supportingArticles(question).slice(0, limit));

    const { answer, mode } = await generateAnswer(question, citations, env);

    const payload: AskResponse = { answer, citations, mode };

    return new Response(JSON.stringify(payload), {
      status: 200,
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch (e) {
    // The failure class only: a message could hold a part of the question.
    const err = e instanceof Error ? e.name : "unknown";
    console.error(`[ask] Unexpected error: ${err}`);
    return new Response(
      JSON.stringify({ error: "An unexpected error occurred. Please try again." }),
      { status: 500, headers: { "Content-Type": "application/json" } }
    );
  }
}
