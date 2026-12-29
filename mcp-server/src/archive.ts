import archiveData from "./generated/archive-data.json" with { type: "json" };

export interface ArticleRecord {
  slug: string;
  title: string;
  published_date: string;
  canonical_url: string;
  local_url: string;
  topics: string[];
  summary: string;
  excerpt: string;
  /** Repository folder; names the published `/articles/<folder>/article.md`. */
  folder?: string;
}

export interface ArchiveData {
  articles: ArticleRecord[];
  topics: Array<{ slug: string; name: string; count: number; local_url?: string }>;
}

export interface EmbeddingMap {
  [slug: string]: number[];
}

/**
 * The URL slug of a topic. It must equal `_slugify` in tools/rebuild_local.py, which
 * names the published `/topics/<slug>/` pages. This server's older slugs
 * (`gdpr-&-data-privacy`, `ai-ci/cd`) and plain topic names give the same slug, so
 * every lookup compares `topicSlug(input)` and keeps accepting them.
 */
export function topicSlug(text: string): string {
  return text
    .toLowerCase()
    .replace(/&/g, "and")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

/** Same number as MIN_ARTICLES_FOR_TOPIC_PAGE in tools/rebuild_local.py: a smaller topic has no page. */
export const MIN_ARTICLES_FOR_TOPIC_PAGE = 5;

// Build topic index from article records. A topic without a page gets no `local_url`.
function buildTopics(articles: ArticleRecord[]) {
  const topicMap = new Map<string, { name: string; count: number }>();
  for (const art of articles) {
    for (const topic of art.topics) {
      const existing = topicMap.get(topic);
      if (existing) {
        existing.count++;
      } else {
        topicMap.set(topic, { name: topic, count: 1 });
      }
    }
  }
  return Array.from(topicMap.values())
    .map(({ name, count }) => {
      const slug = topicSlug(name);
      return count >= MIN_ARTICLES_FOR_TOPIC_PAGE
        ? { slug, name, count, local_url: `/topics/${slug}/` }
        : { slug, name, count };
    })
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

export const archive: ArchiveData = {
  articles: archiveData as ArticleRecord[],
  topics: buildTopics(archiveData as ArticleRecord[]),
};

// Lazy-loaded embeddings (loaded from bundled JSON or fetched at runtime)
let embeddingsCache: EmbeddingMap | null = null;
let embeddingsLoading: Promise<EmbeddingMap> | null = null;

export async function getEmbeddings(
  env: Record<string, unknown>
): Promise<EmbeddingMap> {
  if (embeddingsCache) return embeddingsCache;
  if (embeddingsLoading) return embeddingsLoading;

  embeddingsLoading = loadEmbeddings(env);
  try {
    embeddingsCache = await embeddingsLoading;
    return embeddingsCache;
  } catch (e) {
    embeddingsLoading = null;
    throw e;
  }
}

async function loadEmbeddings(
  env: Record<string, unknown>
): Promise<EmbeddingMap> {
  // Try bundled embeddings first (if they exist in the build)
  try {
    const modulePath = "./generated/embeddings.json";
    const bundled = await import(modulePath);
    if (bundled.default && Object.keys(bundled.default).length > 0) {
      return bundled.default as EmbeddingMap;
    }
  } catch {
    // Bundled embeddings not available
  }

  // Fallback: fetch from raw GitHub
  const githubUrl =
    (env.GITHUB_RAW_URL as string) ||
    "https://raw.githubusercontent.com/First-AI-Movers/articles/main";
  const url = `${githubUrl}/mcp-server/src/generated/embeddings.json`;

  const response = await fetch(url, { cf: { cacheTtl: 86400 } });
  if (!response.ok) {
    throw new Error(`Failed to fetch embeddings: ${response.status}`);
  }
  return (await response.json()) as EmbeddingMap;
}

export function getArticleBySlug(slug: string): ArticleRecord | undefined {
  return archive.articles.find((a) => a.slug === slug);
}

export function listTopics(minArticles: number) {
  return archive.topics.filter((t) => t.count >= minArticles);
}

export function getTopicBySlug(slug: string) {
  const wanted = topicSlug(slug);
  return archive.topics.find((t) => t.slug === wanted);
}

export function getArticlesByTopic(
  topic: string,
  limit: number
): ArticleRecord[] {
  const wanted = topicSlug(topic);
  return archive.articles
    .filter((a) => a.topics.some((t) => topicSlug(t) === wanted))
    .slice(0, limit);
}
