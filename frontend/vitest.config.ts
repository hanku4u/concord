import { defineConfig, mergeConfig } from "vitest/config";
import viteConfig from "./vite.config.ts";

// Hermetic host tests (`10` "Testing"; H6: Vitest, Vue Test Utils, happy-dom): an in-process stub backend, no
// network, no wall-clock sleeps.
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: "happy-dom",
      include: ["tests/**/*.test.ts"],
      restoreMocks: true,
    },
  }),
);
