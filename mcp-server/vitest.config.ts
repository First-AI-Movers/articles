import { cloudflareTest } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    cloudflareTest({
      // Test-only Worker config without the remote-only `ai` binding so the
      // suite runs offline (no Cloudflare credentials). See wrangler.test.jsonc.
      wrangler: { configPath: "./wrangler.test.jsonc" },
      miniflare: {
        compatibilityFlags: ["nodejs_compat"],
      },
    }),
  ],
  test: {
    // The MCP SDK answers a missing resource with this error, but attaches its handler one step late.
    // The tests check the answer itself; every other unhandled error still fails the run.
    onUnhandledError(error): boolean | void {
      if ((error as { code?: number }).code === -32602 && /^MCP error -32602: Resource .* not found$/.test(error.message ?? "")) return false;
    },
    server: {
      deps: {
        inline: ["ajv", "ajv-formats"],
      },
    },
  },
});
