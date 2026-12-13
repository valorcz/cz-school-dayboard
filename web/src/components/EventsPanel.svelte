<script lang="ts">
  import {
    eventTimeLabel,
    formatDateTimeCs,
    parseIsoDateOnly,
    relativeDateBadge,
  } from "../lib/dates";
  import { matchesQuery } from "../lib/search";
  import { dashboard } from "../lib/store.svelte";
  import type { FamilyEvent, SchoolEvent } from "../lib/types";
  import Icon from "./Icon.svelte";

  interface Props {
    targetedEventId: string | null;
    pastOpen: boolean;
    onJumpToMessage: (messageId: number) => void;
  }

  let { targetedEventId, pastOpen = $bindable(false), onJumpToMessage }: Props = $props();

  let searchQuery = $state("");
  let timeFilter = $state<"all" | "upcoming" | "past">("all");
  let sourceFilter = $state<"all" | "school" | "family">("all");

  type UnifiedEvent =
    | { kind: "school"; event: SchoolEvent }
    | { kind: "family"; event: FamilyEvent };

  const data = $derived(dashboard.data);
  const todayIso = $derived(dashboard.todayIso);
  const schoolEvents = $derived(data?.events ?? []);
  const familyEvents = $derived(data?.family_calendar?.events ?? []);

  const filteredEvents = $derived.by(() => {
    const combined: UnifiedEvent[] = [
      ...schoolEvents.map((event) => ({ kind: "school" as const, event })),
      ...familyEvents.map((event) => ({ kind: "family" as const, event })),
    ];
    const linksMap = data?.event_links ?? {};
    return combined.filter((item) => {
      if (sourceFilter !== "all" && item.kind !== sourceFilter) return false;
      const ev = item.event;
      const endDay = (ev.end || ev.start).slice(0, 10);
      const isPast = endDay < todayIso;
      if (timeFilter === "upcoming" && isPast) return false;
      if (timeFilter === "past" && !isPast) return false;
      if (!searchQuery.trim()) return true;
      if (item.kind === "school") {
        const linkedSubjects = (linksMap[item.event.id] ?? []).map((m) => m.subject);
        return matchesQuery(searchQuery, [
          item.event.title,
          item.event.description,
          item.event.created_by,
          item.event.start,
          item.event.end,
          ...linkedSubjects,
        ]);
      }
      return matchesQuery(searchQuery, [
        ev.title,
        ev.description,
        item.event.location,
        item.event.calendar_name,
        ev.start,
        ev.end,
      ]);
    });
  });

  const partitioned = $derived.by(() => {
    const upcoming: UnifiedEvent[] = [];
    const past: UnifiedEvent[] = [];
    for (const item of filteredEvents) {
      const endDay = (item.event.end || item.event.start).slice(0, 10);
      if (endDay >= todayIso) {
        upcoming.push(item);
      } else {
        past.push(item);
      }
    }
    upcoming.sort(
      (a, b) => a.event.start.localeCompare(b.event.start) || a.event.id.localeCompare(b.event.id),
    );
    past.sort(
      (a, b) => b.event.start.localeCompare(a.event.start) || b.event.id.localeCompare(a.event.id),
    );
    return { upcoming, past };
  });

  const hasActiveSearch = $derived(searchQuery.trim().length > 0);

  function formatEventWhen(ev: SchoolEvent | FamilyEvent): string {
    const s = formatDateTimeCs(ev.start);
    const e = formatDateTimeCs(ev.end || ev.start);
    return s === e ? s : `${s} → ${e}`;
  }
</script>

{#snippet eventCard(item: UnifiedEvent, highlightSoon: boolean)}
  {@const ev = item.event}
  {@const rel = relativeDateBadge(ev.start, todayIso, ev.end)}
  {@const links = item.kind === "school" ? (data?.event_links[ev.id] ?? []) : []}
  {@const isSoon = highlightSoon && (rel.kind === "today" || rel.kind === "soon" || rel.kind === "upcoming")}
  <article
    id="event-{ev.id}"
    class="item-row {item.kind === 'family' ? 'is-family' : ''} {isSoon ? 'is-soon' : ''} {targetedEventId === ev.id ? 'is-targeted' : ''}"
  >
    <div class="item-meta">
      {#if item.kind === "family"}
        <span class="badge badge-family">{item.event.calendar_name || dashboard.familyCalendarName}</span>
      {/if}
      <span class="badge badge-{rel.kind}">{rel.text}</span>
      <span class="muted">
        {formatEventWhen(ev)}{item.kind === "family" ? ` (${eventTimeLabel(ev)})` : ""}
      </span>
    </div>
    <h3 class="item-title">{ev.title}</h3>
    {#if item.kind === "family" && item.event.location}
      <p class="item-foot">{item.event.location}</p>
    {/if}
    {#if ev.description}
      <p class="item-desc">{ev.description.trim()}</p>
    {/if}
    {#if item.kind === "school" && item.event.created_by}
      <p class="item-foot">{item.event.created_by}</p>
    {/if}
    {#if item.kind === "school" && (data?.base_url || links.length > 0)}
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
    <h2 id="events-heading"><Icon name="events" /> {familyEvents.length > 0 ? "Akce a rodinný kalendář" : "Školní akce"}</h2>
    <div class="section-head-right">
      <span class="section-sub">
        {partitioned.upcoming.length} nadcházejících · {partitioned.past.length} proběhlých
      </span>
      <span class="source-pill"><span class="source-dot" aria-hidden="true"></span> {dashboard.schoolLabel}</span>
      {#if data?.family_calendar}
        <span class="source-pill"><span class="source-dot is-family" aria-hidden="true"></span> {dashboard.familyCalendarName}</span>
      {/if}
    </div>
  </div>

  {#if schoolEvents.length > 0 || familyEvents.length > 0}
    <div class="ev-toolbar">
      <label class="sr-only" for="event-search">Hledat v akcích</label>
      <input
        id="event-search"
        type="search"
        class="ev-search"
        bind:value={searchQuery}
        placeholder="Hledat akce (název, místo, popis, měsíc)…"
      />
      <div class="ev-filter-group" role="group" aria-label="Filtr času">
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
      {#if familyEvents.length > 0}
        <div class="ev-filter-group" role="group" aria-label="Zdroj akcí">
          <button
            type="button"
            class="ev-filter-btn {sourceFilter === 'all' ? 'is-active' : ''}"
            aria-pressed={sourceFilter === "all"}
            onclick={() => (sourceFilter = "all")}
          >Všechny zdroje</button>
          <button
            type="button"
            class="ev-filter-btn {sourceFilter === 'school' ? 'is-active' : ''}"
            aria-pressed={sourceFilter === "school"}
            onclick={() => (sourceFilter = "school")}
          >Škola</button>
          <button
            type="button"
            class="ev-filter-btn {sourceFilter === 'family' ? 'is-active' : ''}"
            aria-pressed={sourceFilter === "family"}
            onclick={() => (sourceFilter = "family")}
          >Rodina</button>
        </div>
      {/if}
    </div>
  {/if}

  {#if timeFilter !== "past"}
    {#if partitioned.upcoming.length === 0}
      <p class="empty-state">
        {hasActiveSearch ? "Žádná nadcházející akce neodpovídá hledání." : "Žádné nadcházející akce."}
      </p>
    {:else}
      <div class="item-list">
        {#each partitioned.upcoming as item (item.event.id)}
          {@render eventCard(item, true)}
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
          {#each partitioned.past as item (item.event.id)}
            {@render eventCard(item, false)}
          {/each}
        </div>
      </div>
    {:else}
      <details class="disclosure-block" bind:open={pastOpen}>
        <summary>Proběhlé akce ({partitioned.past.length})</summary>
        <div class="item-list">
          {#each partitioned.past as item (item.event.id)}
            {@render eventCard(item, false)}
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

  .item-row.is-family {
    background: color-mix(in oklab, var(--honey-soft) 52%, var(--surface));
  }

  .item-row.is-family.is-soon {
    border-color: color-mix(in oklab, var(--honey) 48%, var(--border));
  }
</style>
