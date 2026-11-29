import { createApp } from "vue";

import { captureInvitation } from "./invite";
import "./style.css";
import App from "./App.vue";
import { makeRouter } from "./router";
import { bootstrap, session } from "./session";

// An invitation code leaves the address bar before anything else runs (`10` P13; SRV-13).
captureInvitation();

// Read the session first, so the router's first navigation already knows the phase (`10` P4).
bootstrap()
  .catch(() => {
    session.phase = "signed-out"; // an unreachable backend: show sign-in, which reports the refusal on use
  })
  .finally(() => {
    const router = makeRouter();
    createApp(App).use(router).mount("#app");
  });
