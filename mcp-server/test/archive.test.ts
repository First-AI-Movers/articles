import { describe, it, expect } from "vitest";
import {
  getArticleBySlug,
  listTopics,
  getTopicBySlug,
  getArticlesByTopic,
  archive,
  topicSlug,
  MIN_ARTICLES_FOR_TOPIC_PAGE,
} from "../src/archive.js";

describe("archive", () => {
  describe("topic slugs", () => {
    // Expected values come from `_slugify` in tools/rebuild_local.py (see test_rebuild_local.py).
    it.each([
      ["GDPR & Data Privacy", "gdpr-and-data-privacy"],
      ["AI CI/CD", "ai-ci-cd"],
      ["European SME AI", "european-sme-ai"],
      ["  (R&D)  ", "randd"],
    ])("gives %s the slug of its site page", (name, slug) => {
      expect(topicSlug(name)).toBe(slug);
    });

    it("links a topic to a plain site path only when the site has its page", () => {
      const small = archive.topics.filter((t) => t.count < MIN_ARTICLES_FOR_TOPIC_PAGE);
      expect(small.length).toBeGreaterThan(0);
      for (const t of small) expect(t, t.name).not.toHaveProperty("local_url");
      for (const t of archive.topics.filter((t) => !small.includes(t))) {
        expect(t.local_url).toMatch(/^\/topics\/[a-z0-9]+(-[a-z0-9]+)*\/$/);
      }
      expect(new Set(archive.topics.map((t) => t.slug)).size).toBe(archive.topics.length);
    });

    it.each([
      ["GDPR & Data Privacy", "gdpr-and-data-privacy", "gdpr-&-data-privacy"],
      ["AI CI/CD", "ai-ci-cd", "ai-ci/cd"],
    ])("finds %s by site slug, older slug and name", (name, slug, older) => {
      const count = archive.articles.filter((a) => a.topics.includes(name)).length;
      expect(count).toBeGreaterThan(0);
      for (const input of [slug, older, name]) {
        expect(getTopicBySlug(input), input).toMatchObject({ name, slug, count });
        expect(getArticlesByTopic(input, 1000), input).toHaveLength(count);
      }
    });
  });

  describe("getArticleBySlug", () => {
    it("returns an article for a known slug", () => {
      const article = archive.articles[0];
      const result = getArticleBySlug(article.slug);
      expect(result).toBeDefined();
      expect(result?.slug).toBe(article.slug);
      expect(result?.title).toBe(article.title);
    });

    it("returns undefined for unknown slug", () => {
      const result = getArticleBySlug("nonexistent-article-slug-12345");
      expect(result).toBeUndefined();
    });
  });

  describe("listTopics", () => {
    it("returns topics with at least min_articles", () => {
      const topics = listTopics(5);
      expect(topics.length).toBeGreaterThan(0);
      for (const t of topics) {
        expect(t.count).toBeGreaterThanOrEqual(5);
        expect(t.slug).toBeDefined();
        expect(t.name).toBeDefined();
        expect(t.local_url).toBeDefined();
      }
    });

    it("filters by higher min_articles", () => {
      const all = listTopics(1);
      const filtered = listTopics(1000);
      expect(filtered.length).toBeLessThanOrEqual(all.length);
    });
  });

  describe("getTopicBySlug", () => {
    it("returns topic for known slug", () => {
      const topic = archive.topics[0];
      const result = getTopicBySlug(topic.slug);
      expect(result).toBeDefined();
      expect(result?.slug).toBe(topic.slug);
    });

    it("returns undefined for unknown slug", () => {
      const result = getTopicBySlug("nonexistent-topic-12345");
      expect(result).toBeUndefined();
    });
  });

  describe("getArticlesByTopic", () => {
    it("returns articles for a known topic", () => {
      const topic = archive.topics[0];
      const articles = getArticlesByTopic(topic.slug, 5);
      expect(articles.length).toBeGreaterThan(0);
      expect(articles.length).toBeLessThanOrEqual(5);
      for (const a of articles) {
        expect(
          a.topics.some((t) => topicSlug(t) === topic.slug)
        ).toBe(true);
      }
    });

    it("returns empty array for unknown topic", () => {
      const articles = getArticlesByTopic("nonexistent-topic-12345", 5);
      expect(articles).toEqual([]);
    });

    it("respects limit", () => {
      const topic = archive.topics[0];
      const articles3 = getArticlesByTopic(topic.slug, 3);
      expect(articles3.length).toBeLessThanOrEqual(3);
    });
  });
});
