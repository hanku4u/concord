// Routes are history-mode paths (`10` P2; H5: vue-router). A path carries only opaque identifiers, never a
// credential or invitation code. Navigation follows the session phase (P4, P6).
import { createRouter, createWebHistory, type RouteLocationRaw } from "vue-router";

import { session } from "./session";
import Restricted from "./views/Restricted.vue";
import Shell from "./views/Shell.vue";
import SignIn from "./views/SignIn.vue";

export function makeRouter() {
  const router = createRouter({
    history: createWebHistory(),
    routes: [
      { path: "/", name: "home", component: Shell },
      { path: "/servers/new", name: "new-server", component: Shell },
      { path: "/servers/:server", name: "server", component: Shell },
      { path: "/servers/:server/channels/:channel", name: "channel", component: Shell },
      { path: "/sign-in", name: "sign-in", component: SignIn },
      { path: "/password-change", name: "restricted", component: Restricted },
      { path: "/:rest(.*)*", redirect: "/" },
    ],
  });
  router.beforeEach((to): RouteLocationRaw | true => {
    const wanted = { "signed-out": "sign-in", restricted: "restricted", ready: null, loading: null }[session.phase];
    if (wanted && to.name !== wanted) return { name: wanted };
    if (session.phase === "ready" && (to.name === "sign-in" || to.name === "restricted")) return { name: "home" };
    return true;
  });
  return router;
}
