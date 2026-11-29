// Routes are history-mode paths (`10` P2; H5: vue-router). A path carries only opaque identifiers, never a
// credential or invitation code. Navigation follows the session phase (P4, P6).
import { createRouter, createWebHistory, type RouteLocationRaw } from "vue-router";

import { session } from "./session";
import Restricted from "./views/Restricted.vue";
import Shell from "./views/Shell.vue";
import Register from "./views/Register.vue";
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
      { path: "/register", name: "register", component: Register },
      { path: "/settings", name: "settings", component: Shell },
      { path: "/password-change", name: "restricted", component: Restricted },
      { path: "/:rest(.*)*", redirect: "/" },
    ],
  });
  const signedOutPages = new Set(["sign-in", "register"]);
  router.beforeEach((to): RouteLocationRaw | true => {
    if (session.phase === "signed-out" && !signedOutPages.has(String(to.name))) return { name: "sign-in" };
    if (session.phase === "restricted" && to.name !== "restricted") return { name: "restricted" };
    if (session.phase === "ready" && (signedOutPages.has(String(to.name)) || to.name === "restricted")) {
      return { name: "home" };
    }
    return true;
  });
  return router;
}
