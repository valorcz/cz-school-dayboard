<script lang="ts">
  import { formatDateTimeCs } from "../lib/dates";
  import { matchesQuery } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import Icon from "./Icon.svelte";
  import MessageNodes from "./MessageNodes.svelte";

  interface Props {
    targetedMsgId: number | null;
    searchQuery: string;
    filterMode: "all" | "unread" | "full" | "archived";
    forcedOpenIds: number[];
  }

  let {
    targetedMsgId,
    searchQuery = $bindable(""),
    filterMode = $bindable<"all" | "unread" | "full" | "archived">("all"),
    forcedOpenIds,
  }: Props = $props();

  let visibleLimit = $state(50);
  let openOverrides = $state<Record<number, boolean>>({});

  const data = $derived(dashboard.data);
  const inbox = $derived(data?.inbox ?? []);
  const messagesMap = $derived(data?.messages ?? {});
  const unreadCount = $derived(inbox.filter((m) => m.unread).length);
  const cachedCount = $derived(Object.keys(messagesMap).length);
  const archivedCount = $derived(inbox.filter((m) => Boolean(m.archived)).length);

  const filteredInbox = $derived.by(() => {
    return inbox.filter((msg) => {
      const detail = messagesMap[String(msg.id)];
      if (filterMode === "unread" && !msg.unread) return false;
      if (filterMode === "full" && !detail) return false;
      if (filterMode === "archived" && !msg.archived) return false;
      return matchesQuery(searchQuery, [
        msg.subject,
        msg.sender,
        detail?.recipients ?? "",
        msg.preview,
        detail?.body_text ?? "",
        msg.sent,
      ]);
    });
  });

  $effect(() => {
    if (targetedMsgId !== null) {
      const idx = filteredInbox.findIndex((m) => m.id === targetedMsgId);
      if (idx >= visibleLimit) {
        visibleLimit = idx + 10;
      }
    }
  });

  $effect(() => {
    for (const id of forcedOpenIds) {
      if (openOverrides[id] !== true) {
        openOverrides[id] = true;
      }
    }
  });

  const displayedInbox = $derived(filteredInbox.slice(0, visibleLimit));
  const firstFullMsgId = $derived(
    displayedInbox.find((m) => Boolean(messagesMap[String(m.id)]))?.id ?? null,
  );

  function isMessageOpen(msg: (typeof displayedInbox)[number], idx: number): boolean {
    if (msg.id in openOverrides) {
      return openOverrides[msg.id];
    }
    return msg.unread || idx === 0 || msg.id === firstFullMsgId || forcedOpenIds.includes(msg.id);
  }

  const allDisplayedOpen = $derived(
    displayedInbox.length > 0 && displayedInbox.every((m, idx) => isMessageOpen(m, idx)),
  );

  function toggleAllDisplayed(): void {
    const nextOpen = !allDisplayedOpen;
    const next: Record<number, boolean> = { ...openOverrides };
    for (const msg of displayedInbox) {
      next[msg.id] = nextOpen;
    }
    openOverrides = next;
  }
</script>

<section id="zpravy" class="section-card" aria-labelledby="messages-heading">
  <div class="section-head">
    <h2 id="messages-heading"><Icon name="messages" /> Zprávy</h2>
    <div class="section-head-right">
      <span class="section-sub">
        {inbox.length} celkem · {unreadCount} nepřečtených · {cachedCount} staženo{#if archivedCount > 0} · {archivedCount} v archivu{/if}
      </span>
      <span class="source-pill"><span class="source-dot" aria-hidden="true"></span> {dashboard.schoolLabel}</span>
    </div>
  </div>

  {#if inbox.length === 0}
    <p class="empty-state">Schránka je prázdná.</p>
  {:else}
    <div class="msg-toolbar">
      <label class="sr-only" for="msg-search">Hledat ve zprávách</label>
      <input
        id="msg-search"
        type="search"
        class="msg-search"
        bind:value={searchQuery}
        placeholder="Hledat předmět, učitele nebo text…"
      />
      <div class="filter-group" role="group" aria-label="Filtr zpráv">
        <button
          type="button"
          class="filter-btn {filterMode === 'all' ? 'is-active' : ''}"
          aria-pressed={filterMode === "all"}
          onclick={() => (filterMode = "all")}
        >Vše</button>
        <button
          type="button"
          class="filter-btn {filterMode === 'unread' ? 'is-active' : ''}"
          aria-pressed={filterMode === "unread"}
          onclick={() => (filterMode = "unread")}
        >Nepřečtené</button>
        <button
          type="button"
          class="filter-btn {filterMode === 'full' ? 'is-active' : ''}"
          aria-pressed={filterMode === "full"}
          onclick={() => (filterMode = "full")}
        >Se staženým textem</button>
        {#if archivedCount > 0}
          <button
            type="button"
            class="filter-btn {filterMode === 'archived' ? 'is-active' : ''}"
            aria-pressed={filterMode === "archived"}
            onclick={() => (filterMode = "archived")}
          >Archiv ({archivedCount})</button>
        {/if}
        {#if displayedInbox.length > 0}
          <button
            type="button"
            class="filter-btn"
            onclick={toggleAllDisplayed}
          >{allDisplayedOpen ? "Sbalit vše" : "Rozbalit vše"}</button>
        {/if}
      </div>
    </div>

    {#if filteredInbox.length === 0}
      <p class="empty-state">Žádná zpráva neodpovídá filtru.</p>
    {:else}
      <div class="msg-list">
        {#each displayedInbox as msg, idx (msg.id)}
          {@const detail = messagesMap[String(msg.id)]}
          {@const isOpen = isMessageOpen(msg, idx)}
          <details
            id="msg-{msg.id}"
            class="msg-item {targetedMsgId === msg.id ? 'is-targeted' : ''}"
            data-unread={msg.unread ? "true" : "false"}
            open={isOpen}
            ontoggle={(e) => {
              openOverrides[msg.id] = e.currentTarget.open;
            }}
          >
            <summary>
              <span class="msg-summary-main">
                <span class="msg-subject">{msg.subject || "(bez předmětu)"}</span>
                <span class="msg-subline">{msg.sender} · {formatDateTimeCs(msg.sent)}</span>
              </span>
              <span class="msg-summary-badges">
                {#if msg.unread}
                  <span class="badge badge-danger">Nepřečteno</span>
                {/if}
                {#if msg.archived}
                  <span class="badge badge-muted">Archiv</span>
                {/if}
                {#if detail}
                  <span class="badge badge-ok">Celý text</span>
                {:else}
                  <span class="badge badge-muted">Náhled</span>
                {/if}
              </span>
            </summary>
            <div class="msg-content">
              {#if detail}
                {#if detail.recipients}
                  <p class="msg-recipients"><strong>Komu:</strong> {detail.recipients}</p>
                {/if}
                <div class="msg-prose">
                  {#if detail.body && detail.body.length > 0}
                    <MessageNodes nodes={detail.body} />
                  {:else if detail.body_text}
                    <p>{detail.body_text}</p>
                  {:else}
                    <p><em>Prázdný obsah</em></p>
                  {/if}
                </div>
              {:else}
                <p>{msg.preview || "Pouze náhled."}</p>
                {#if msg.unread}
                  <p class="muted">
                    Nepřečtená zpráva — zobrazen náhled, aby na Edookitu zůstala nepřečtená. Pro
                    stažení celého textu (označí ji jako přečtenou) spusťte <code>make sync-unread</code>.
                  </p>
                {:else}
                  <p class="muted">
                    Plný text nebyl stažen (spusťte <code>make sync MAX_MESSAGES=50</code> nebo <code>make backfill</code>).
                  </p>
                {/if}
              {/if}
            </div>
          </details>
        {/each}
      </div>
      {#if filteredInbox.length > visibleLimit}
        <div class="msg-pagination">
          <button
            type="button"
            class="btn-chip"
            onclick={() => (visibleLimit += 50)}
          >
            Zobrazit dalších 50 (zobrazeno {displayedInbox.length} z {filteredInbox.length})
          </button>
        </div>
      {/if}
    {/if}
  {/if}
</section>

<style>
  .msg-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
    margin-block-end: 0.85rem;
  }

  .msg-search {
    flex: 1 1 220px;
    min-inline-size: 0;
    padding: 0.45rem 0.7rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.9rem;
  }

  .filter-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .filter-btn {
    padding: 0.4rem 0.7rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface-alt);
    color: var(--text);
    font: inherit;
    font-size: 0.82rem;
    font-weight: 600;
    cursor: pointer;
  }

  .filter-btn.is-active {
    background: var(--accent);
    border-color: var(--accent);
    color: #ffffff;
  }

  .msg-list {
    display: grid;
    gap: 0.6rem;
  }

  .msg-item {
    border: 1px solid var(--border);
    border-radius: 10px;
    background: color-mix(in srgb, var(--surface-alt) 25%, var(--surface));
  }

  .msg-pagination {
    display: flex;
    justify-content: center;
    margin-block-start: 0.9rem;
  }

  .msg-item[data-unread="true"] {
    border-color: color-mix(in srgb, var(--danger) 55%, var(--border));
  }

  .msg-item > summary {
    justify-content: space-between;
  }

  .msg-summary-main {
    display: flex;
    flex-direction: column;
    gap: 0.12rem;
    min-inline-size: 0;
    margin-inline-end: auto;
  }

  .msg-subject {
    font-size: 0.95rem;
  }

  .msg-subline {
    font-size: 0.8rem;
    font-weight: 400;
    color: var(--muted);
  }

  .msg-summary-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    flex-shrink: 0;
  }

  .msg-content {
    padding: 0.2rem 0.9rem 0.85rem 2.25rem;
    border-block-start: 1px solid var(--border);
    font-size: 0.92rem;
  }

  .msg-prose :global(p:first-child) {
    margin-block-start: 0.5rem;
  }

  .msg-prose :global(a) {
    color: var(--accent);
    overflow-wrap: anywhere;
  }
</style>
