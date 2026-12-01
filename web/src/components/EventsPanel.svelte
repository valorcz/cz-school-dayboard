<script lang="ts">
  import { formatDateTimeCs, parseIsoDateOnly, relativeDateBadge } from "../lib/dates";
  import { matchesQuery } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import type { SchoolEvent } from "../lib/types";
  import Icon from "./Icon.svelte";

  interface Props {
    targetedEventId: string | null;
    pastOpen: boolean;
    onJumpToMessage: (messageId: number) => void;
  }

  let { targetedEventId, pastOpen = $bindable(false), onJumpToMessage }: Props = $props();

  let searchQuery = $state("");
  let timeFilter = $state<"all" | "upcoming" | "past">("all");

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);

  const filteredEvents = $derived.by(() => {
    const allEvents = data?.events ?? [];
    const linksMap = data?.event_links ?? {};
    return allEvents.filter((ev) => {
      const endDay = (ev.end || ev.start).slice(0, 10);
      const isPast = endDay < todayIso;
      if (timeFilter === "upcoming" && isPast) return false;
      if (timeFilter === "past" && !isPast) return false;
      if (!searchQuery.trim()) return true;
      const linkedSubjects = (linksMap[ev.id] ?? []).map((m) => m.subject);
      return matchesQuery(searchQuery, [
        ev.title,
        ev.description,
        ev.created_by,
        ev.start,
        ev.end,
        ...linkedSubjects,
      ]);
    });
  });

  const partitioned = $derived.by(() => {
    const upcoming: SchoolEvent[] = [];
    const past: SchoolEvent[] = [];
    for (const ev of filteredEvents) {
      const endDay = (ev.end || ev.start).slice(0, 10);
      if (endDay >= todayIso) {
        upcoming.push(ev);
      } else {
        past.push(ev);
      }
    }
    upcoming.sort((a, b) => a.start.localeCompare(b.start));
    past.sort((a, b) => b.start.localeCompare(a.start));
    return { upcoming, past };
  });

  const hasActiveSearch = $derived(searchQuery.trim().length > 0);

  function formatEventWhen(ev: SchoolEvent): string {
    const s = formatDateTimeCs(ev.start);
    const e = formatDateTimeCs(ev.end || ev.start);
    return s === e ? s : `${s} → ${e}`;
  }
</script>

{#snippet eventCard(ev: SchoolEvent, highlightSoon: boolean)}
  {@const rel = relativeDateBadge(ev.start, todayIso, ev.end)}
  {@const links = data?.event_links[ev.id] ?? []}
  {@const isSoon = highlightSoon && (rel.kind === "today" || rel.kind === "soon" || rel.kind === "upcoming")}
  <article
    id="event-{ev.id}"
    class="item-row {isSoon ? 'is-soon' : ''} {targetedEventId === ev.id ? 'is-targeted' : ''}"
  >
    <div class="item-meta">
      <span class="badge badge-{rel.kind}">{rel.text}</span>
      <span class="muted">{formatEventWhen(ev)}</span>
    </div>
    <h3 class="item-title">{ev.title}</h3>
    {#if ev.description}
      <p class="item-desc">{ev.description.trim()}</p>
    {/if}
    {#if ev.created_by}
      <p class="item-foot">{ev.created_by}</p>
    {/if}
    {#if data?.base_url || links.length > 0}
      <div class="item-links">
        {#if data?.base_url}
          <a
            class="ext-detail-link"
            href="{data.base_url.replace(/\/$/, '')}/timetable/detail?event={ev.id}"
            target="_blank"
            rel="noopener noreferrer"
          >
            Detail v Edookitu ↗
          </a>
        {/if}
        {#each links as m}
          <a
            class="msg-link-chip"
            href="#msg-{m.message_id}"
            onclick={() => onJumpToMessage(m.message_id)}
          >
            ✉ {m.subject} ({parseIsoDateOnly(m.sent).getDate()}.{parseIsoDateOnly(m.sent).getMonth() + 1}.)
          </a>
        {/each}
      </div>
    {/if}
  </article>
{/snippet}

<section id="akce" class="section-card" aria-labelledby="events-heading">
  <div class="section-head">
    <h2 id="events-heading"><Icon name="events" /> Školní akce</h2>
    <div class="section-head-right">
      <span class="section-sub">
        {partitioned.upcoming.length} nadcházejících · {partitioned.past.length} proběhlých
      </span>
      <span class="source-pill"><span class="source-dot" aria-hidden="true"></span> {dashboard.schoolLabel}</span>
    </div>
  </div>

  {#if (data?.events ?? []).length > 0}
    <div class="ev-toolbar">
      <label class="sr-only" for="event-search">Hledat ve školních akcích</label>
      <input
        id="event-search"
        type="search"
        class="ev-search"
        bind:value={searchQuery}
        placeholder="Hledat akce (název, popis, měsíc)…"
      />
      <div class="ev-filter-group" role="group" aria-label="Filtr akcí">
        <button
          type="button"
          class="ev-filter-btn {timeFilter === 'all' ? 'is-active' : ''}"
          aria-pressed={timeFilter === "all"}
          onclick={() => (timeFilter = "all")}
        >Vše</button>
        <button
          type="button"
          class="ev-filter-btn {timeFilter === 'upcoming' ? 'is-active' : ''}"
          aria-pressed={timeFilter === "upcoming"}
          onclick={() => (timeFilter = "upcoming")}
        >Nadcházející</button>
        <button
          type="button"
          class="ev-filter-btn {timeFilter === 'past' ? 'is-active' : ''}"
          aria-pressed={timeFilter === "past"}
          onclick={() => (timeFilter = "past")}
        >Proběhlé</button>
      </div>
    </div>
  {/if}

  {#if timeFilter !== "past"}
    {#if partitioned.upcoming.length === 0}
      <p class="empty-state">
        {hasActiveSearch ? "Žádná nadcházející akce neodpovídá hledání." : "Žádné nadcházející školní akce."}
      </p>
    {:else}
      <div class="item-list">
        {#each partitioned.upcoming as ev (ev.id)}
          {@render eventCard(ev, true)}
        {/each}
      </div>
    {/if}
  {/if}

  {#if timeFilter !== "upcoming" && partitioned.past.length > 0}
    {#if timeFilter === "past" || hasActiveSearch}
      <div class="ev-past-direct">
        {#if timeFilter === "all"}
          <h3 class="ev-subhead">Proběhlé akce ({partitioned.past.length})</h3>
        {/if}
        <div class="item-list">
          {#each partitioned.past as ev (ev.id)}
            {@render eventCard(ev, false)}
          {/each}
        </div>
      </div>
    {:else}
      <details class="disclosure-block" bind:open={pastOpen}>
        <summary>Proběhlé akce ({partitioned.past.length})</summary>
        <div class="item-list">
          {#each partitioned.past as ev (ev.id)}
            {@render eventCard(ev, false)}
          {/each}
        </div>
      </details>
    {/if}
  {:else if timeFilter === "past" && partitioned.past.length === 0}
    <p class="empty-state">Žádné proběhlé akce neodpovídají hledání.</p>
  {/if}
</section>

<style>
  .ev-toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    margin-block-end: 0.85rem;
  }

  .ev-search {
    flex: 1 1 200px;
    min-inline-size: 0;
    padding: 0.42rem 0.68rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.88rem;
  }

  .ev-filter-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  .ev-filter-btn {
    padding: 0.36rem 0.65rem;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--surface-alt);
    color: var(--text);
    font: inherit;
    font-size: 0.8rem;
    font-weight: 600;
    cursor: pointer;
  }

  .ev-filter-btn.is-active {
    background: var(--accent);
    border-color: var(--accent);
    color: #ffffff;
  }

  .ev-past-direct {
    margin-block-start: 0.9rem;
  }

  .ev-subhead {
    margin: 0 0 0.55rem;
    font-size: 0.92rem;
    color: var(--muted);
  }

  .item-row {
    content-visibility: auto;
    contain-intrinsic-size: auto 96px;
  }
</style>
