// Routes are history-mode paths (`10` P2; H5: vue-router). A path carries only opaque identifiers, never a
// credential or invitation code. Navigation follows the session phase (P4, P6).
import { createRouter, createWebHistory, type RouteLocationRaw } from "vue-router";

import { captureInvitation, dropInvitation } from "./invite";
import { session } from "./session";
import Restricted from "./views/Restricted.vue";
import Shell from "./views/Shell.vue";
import Join from "./views/Join.vue";
import Register from "./views/Register.vue";
import SignIn from "./views/SignIn.vue";

export function makeRouter() {
  captureInvitation(); // before the router records the current URL in history state (P13)
  const router = createRouter({
    history: createWebHistory(),
    routes: [
      { path: "/", name: "home", component: Shell },
      { path: "/servers/new", name: "new-server", component: Shell },
      { path: "/dms", name: "dms", component: Shell },
      { path: "/admin", name: "admin", component: Shell },
      { path: "/admin/recovery", name: "admin-recovery", component: Shell },
      { path: "/admin/sessions", name: "admin-sessions", component: Shell },
      { path: "/admin/audit", name: "admin-audit", component: Shell },
      { path: "/admin/direct-messages", name: "admin-dm", component: Shell },
      { path: "/dms/:conversation", name: "dm", component: Shell },
      { path: "/servers/:server", name: "server", component: Shell },
      { path: "/servers/:server/invite", name: "invite", component: Shell },
      { path: "/servers/:server/new-channel", name: "new-channel", component: Shell },
      { path: "/servers/:server/settings", name: "server-settings", component: Shell },
      { path: "/servers/:server/channels/:channel/access", name: "channel-access", component: Shell },
      { path: "/servers/:server/channels/:channel", name: "channel", component: Shell },
      { path: "/sign-in", name: "sign-in", component: SignIn },
      { path: "/register", name: "register", component: Register },
      { path: "/join", name: "join", component: Join }, // the code travels in the fragment (P13)
      { path: "/settings", name: "settings", component: Shell },
      { path: "/password-change", name: "restricted", component: Restricted },
      { path: "/:rest(.*)*", redirect: "/" },
    ],
  });
  const signedOutPages = new Set(["sign-in", "register", "join"]);
  router.beforeEach((to): RouteLocationRaw | true => {
    if (session.phase === "signed-out" && !signedOutPages.has(String(to.name))) return { name: "sign-in" };
    if (session.phase === "restricted" && to.name !== "restricted") {
      dropInvitation(); // a restricted session can only change its password: the code is not used (P6, P13)
      return { name: "restricted" };
    }
    if (session.phase === "ready" && to.name !== "join"
        && (signedOutPages.has(String(to.name)) || to.name === "restricted")) {
      return { name: "home" };
    }
    return true;
  });
  return router;
}
