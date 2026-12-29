import { describe, it, expect } from "vitest";
import worker from "../src/index.js";
import { archive, MIN_ARTICLES_FOR_TOPIC_PAGE } from "../src/archive.js";

const env = { ARCHIVE_SITE_URL: "https://articles.firstaimovers.com" };
const ctx = {} as ExecutionContext;

async function rpc(method: string, params: Record<string, unknown> = {}) {
  const response = await worker.fetch(new Request("https://articles-api.firstaimovers.com/mcp", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  }), env, ctx);
  const body = await response.text();
  const data = body.split("\n").find((line) => line.startsWith("data: "));
  return JSON.parse(data ? data.slice(6) : body);
}

describe("Archive resources over MCP", () => {
  it("lists the corpus as a resource, and articles and topics as templates", async () => {
    const listed = await rpc("resources/list");
    expect(listed.result.resources.map((r: { uri: string }) => r.uri)).toEqual(["firstaimovers://corpus"]);
    const templates = await rpc("resources/templates/list");
    expect(templates.result.resourceTemplates.map((t: { uriTemplate: string }) => t.uriTemplate))
      .toEqual(["firstaimovers://article/{slug}", "firstaimovers://topic/{+slug}"]);
  });

  it("reads one article by its slug", async () => {
    const article = archive.articles[0];
    const answer = await rpc("resources/read", { uri: `firstaimovers://article/${article.slug}` });
    expect(JSON.parse(answer.result.contents[0].text).title).toBe(article.title);
  });

  it("reads every topic by its slug", async () => {
    for (const topic of archive.topics) {
      // The slug this server gave out before it used the site's own.
      const older = topic.name.toLowerCase().replace(/\s+/g, "-");
      for (const slug of new Set([topic.slug, older, encodeURIComponent(older)])) {
        const answer = await rpc("resources/read", { uri: `firstaimovers://topic/${slug}` });
        expect(answer.error, slug).toBeUndefined();
        const read = JSON.parse(answer.result.contents[0].text);
        expect(read).toMatchObject({ slug: topic.slug, name: topic.name, article_count: topic.count });
        expect(read.local_url, slug).toBe(topic.count >= MIN_ARTICLES_FOR_TOPIC_PAGE ? `/topics/${topic.slug}/` : undefined);
      }
    }
  });

  it.each(["gdpr-and-data-privacy", "gdpr-&-data-privacy"])("every topic tool accepts %s", async (topic) => {
    const call = async (name: string, args: Record<string, unknown>) =>
      JSON.parse((await rpc("tools/call", { name, arguments: args })).result.content[0].text);
    expect(await call("get_topic_intro", { topic })).toMatchObject({
      slug: "gdpr-and-data-privacy", local_url: "/topics/gdpr-and-data-privacy/",
    });
    expect((await call("get_quick_reads", { topic, limit: 3 })).count).toBe(3);
    expect((await call("search_articles", { query: "GDPR", topic, limit: 3 })).count).toBe(3);
    const listed = await call("list_topics", {});
    expect(listed.topics.map((t: { slug: string }) => t.slug)).toContain("gdpr-and-data-privacy");
  });

  it.each(["article/no-such-article", "topic/no-such-topic", "article/%E0%A4%A"])("answers an unknown or broken address with an error: %s", async (path) => {
    const answer = await rpc("resources/read", { uri: `firstaimovers://${path}` });
    expect(answer.result).toBeUndefined();
    expect(answer.error.code).toBe(-32602);
  });
});
