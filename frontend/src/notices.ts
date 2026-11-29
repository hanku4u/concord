// Deployment-wide notices (`10` P10): `unavailable` shows one banner naming no cause beyond "temporarily
// unavailable", cleared by the next successful request.
import { reactive } from "vue";

export const notices = reactive({ unavailable: false });
