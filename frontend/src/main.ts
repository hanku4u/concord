import { createApp } from "vue";

import "./style.css";
import App from "./App.vue";
import { makeRouter } from "./router";
import { bootstrap, session } from "./session";

// Read the session first, so the router's first navigation already knows the phase (`10` P4).
bootstrap()
  .catch(() => {
    session.phase = "signed-out"; // an unreachable backend: show sign-in, which reports the refusal on use
  })
  .finally(() => {
    const router = makeRouter();
    createApp(App).use(router).mount("#app");
  });
