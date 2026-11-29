// Mount the host as `main.ts` does, on fresh modules, for each test.
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { vi } from "vitest";

export type Started = {
  session: typeof import("../src/session");
  client: typeof import("../src/api/client");
  clock: typeof import("../src/clock");
  router: ReturnType<typeof import("../src/router").makeRouter>;
  wrapper: VueWrapper;
};

let mounted: VueWrapper | null = null;

export async function start(path = "/", before?: (clock: typeof import("../src/clock")) => void): Promise<Started> {
  vi.resetModules();
  const sessionModule = await import("../src/session");
  const client = await import("../src/api/client");
  const clock = await import("../src/clock");
  before?.(clock);
  const { makeRouter } = await import("../src/router");
  const App = (await import("../src/App.vue")).default;
  await sessionModule.bootstrap().catch(() => undefined);
  const router = makeRouter();
  mounted = mount(App, { global: { plugins: [router] }, attachTo: document.body });
  await router.push(path);
  await router.isReady();
  await flushPromises();
  return { session: sessionModule, client, clock, router, wrapper: mounted };
}

export function unmount(): void {
  mounted?.unmount();
  mounted = null;
}
