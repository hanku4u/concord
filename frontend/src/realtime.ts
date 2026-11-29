// What each stream kind does with its events (`10` P26), its resync (P28), and lost access (P29). Event rows carry no
// body (RT-4), so a body always comes from HTTP; control and personal events re-read what they affect.
import { live, type EventFrame, type Stream } from "./live";
import { refreshSession, session } from "./session";
import { drop, fetchOne, find, has, reloadNewest, tombstone } from "./stores/messages";
import { loadConversations } from "./stores/conversations";
import { accessRevision, loadServer, loadServers, servers } from "./stores/servers";

async function applyMessage(event: EventFrame): Promise<void> {
  const container = event.stream_id;
  const message = event.subject.message;
  // Applied even while the first page is still loading: the merge rules keep whichever copy is current.
  switch (event.event_type) {
    case "message.created":
      // The sender's own HTTP result may already be here (P26); otherwise fetch exactly this message.
      if (!has(container, message)) await fetchOne(container, event.stream_sequence);
      return;
    case "message.edited": {
      const loaded = find(container, message);
      if (loaded) await fetchOne(container, loaded.stream_sequence);
      return;
    }
    case "message.deleted":
      tombstone(container, message); // the body leaves memory at once (Q16f)
      return;
  }
}

function serverOf(channel: string): string | undefined {
  for (const [server, channels] of Object.entries(servers.channels)) {
    if (channels.some((c) => c.id === channel)) return server;
  }
  return undefined;
}

const messageStream = {
  apply: applyMessage,
  async resync(stream: Stream) {
    await reloadNewest(stream.id);
  },
  /** P30: a newer version of a message event refetches that one message. */
  async refetch(event: EventFrame) {
    const loaded = find(event.stream_id, event.subject.message);
    if (event.event_type === "message.created") await fetchOne(event.stream_id, event.stream_sequence);
    else if (loaded) await fetchOne(event.stream_id, loaded.stream_sequence);
  },
  async lost(stream: Stream) {
    drop(stream.id);
    const server = serverOf(stream.id);
    if (server) await loadServer(server).catch(() => undefined);
  },
};

live.handle("channel", messageStream);
live.handle("conversation", messageStream);

live.handle("server", {
  async apply(event) {
    const server = event.stream_id;
    const mine = event.subject.account === session.account?.id;
    switch (event.event_type) {
      case "server.renamed":
      case "server.deleted":
        await loadServers();
        return;
      case "membership.left":
      case "membership.removed":
        if (mine) {
          delete servers.details[server];
          await loadServers();
          return;
        }
        break;
      case "role.instance_authority_changed":
        if (mine) await refreshSession();
        break;
    }
    if (event.event_type.startsWith("channel_access.")) accessRevision.count += 1; // an open access list re-reads
    // Channels, access, memberships, and roles: re-read the server's channels and roster (P26).
    if (servers.details[server]) await loadServer(server);
  },
  async resync(stream) {
    await loadServers();
    if (servers.details[stream.id]) await loadServer(stream.id);
  },
  async lost(stream) {
    delete servers.details[stream.id];
    delete servers.channels[stream.id];
    await loadServers();
  },
});

live.handle("account", {
  async apply(event) {
    if (event.event_type === "notice.acknowledged") await refreshSession();
    if (event.event_type === "conversation.created") await loadConversations(); // P26
  },
  async resync() {
    await refreshSession();
  },
  lost() {},
});
