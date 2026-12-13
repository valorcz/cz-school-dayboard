<script lang="ts">
  import {
    buildDayCardModel,
    buildPeriodLookup,
    formatEventSpanLabel,
    type CalendarInspectItem,
    type DayCardEvent,
    type UnifiedCalendarEvent,
  } from "../lib/calendar";
  import {
    WEEKDAYS_CS,
    WEEKDAYS_SHORT_CS,
    csWeekdayIndex,
    formatTimeOnly,
    parseIsoDateOnly,
  } from "../lib/dates";
  import { dashboard } from "../lib/store.svelte";
  import type { Lesson, Period, WeatherDaily } from "../lib/types";
  import { formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";

  interface Props {
    weekDays: string[];
    todayIso: string;
    lessons: Lesson[];
    periods: Period[];
    events: UnifiedCalendarEvent[];
    dailyWeatherMap: Map<string, WeatherDaily>;
    weekendEvents: UnifiedCalendarEvent[];
    showWeekends: boolean;
    onToggleWeekends: () => void;
    onInspect: (item: CalendarInspectItem) => void;
    onJumpToMessage: (messageId: number) => void;
  }

  let {
    weekDays,
    todayIso,
    lessons,
    periods,
    events,
    dailyWeatherMap,
    weekendEvents,
    showWeekends,
    onToggleWeekends,
    onInspect,
    onJumpToMessage,
  }: Props = $props();

  const data = $derived(dashboard.data);
  const periodNumByStart = $derived(buildPeriodLookup(periods));

  const dayCards = $derived(
    weekDays.map((dayIso) => buildDayCardModel(dayIso, lessons, events, periodNumByStart)),
  );

  function inspectUnified(item: UnifiedCalendarEvent): void {
    onInspect(
      item.kind === "school"
        ? { kind: "school-event", event: item.event }
        : { kind: "family-event", event: item.event },
    );
  }

  function truncate(text: string, limit = 26): string {
    return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
  }
</script>

{#snippet eventCardItem(entry: DayCardEvent)}
  {@const item = entry.item}
  {@const ev = item.event}
  {@const links = item.kind === "school" ? (data?.event_links[ev.id] ?? []) : []}
  <div class="dc-ev is-{item.kind}">
    <div class="dc-ev-top">
      <span class="badge {item.kind === 'school' ? 'badge-event' : 'badge-family'}">
        {item.kind === "school" ? "Škola" : "Rodina"} · {entry.timeLabel}
      </span>
      {#if entry.overlapMinutes > 0}
        <span class="badge badge-warn">Překryv {entry.overlapMinutes} min</span>
      {:else if entry.gapMinutes !== null}
        <span class="dc-gap-pill">volno {entry.gapMinutes} min</span>
      {/if}
    </div>
    <button
      type="button"
      class="dc-ev-title"
      onclick={() => inspectUnified(item)}
    >
      {ev.title}
    </button>
    {#if item.kind === "family" && item.event.location}
      <div class="dc-ev-loc">{item.event.location}</div>
    {/if}
    {#if links.length > 0}
      <div class="dc-ev-links">
        {#each links as m}
          {@const sd = parseIsoDateOnly(m.sent)}
          <button
            type="button"
            class="msg-link-chip"
            onclick={() => onJumpToMessage(m.message_id)}
          >
            ✉ {truncate(m.subject)} ({sd.getDate()}.{sd.getMonth() + 1}.)
          </button>
        {/each}
      </div>
    {/if}
  </div>
{/snippet}

<div class="dc-grid">
  {#each dayCards as card (card.dayIso)}
    {@const d = parseIsoDateOnly(card.dayIso)}
    {@const dw = dailyWeatherMap.get(card.dayIso)}
    {@const isToday = card.dayIso === todayIso}
    {@const hasAnything =
      card.bannerEvents.length > 0 ||
      card.lessons.length > 0 ||
      card.beforeSchoolEvents.length > 0 ||
      card.duringSchoolEvents.length > 0 ||
      card.afterSchoolEvents.length > 0}

    <article class="dc-card {isToday ? 'is-today' : ''}">
      <header class="dc-head">
        <div class="dc-head-day">
          <h3>{WEEKDAYS_CS[csWeekdayIndex(d)]} <span>{d.getDate()}.{d.getMonth() + 1}.</span></h3>
          {#if isToday}
            <span class="badge badge-accent">Dnes</span>
          {/if}
        </div>
        {#if dw}
          <div
            class="dc-weather"
            title="{dw.label ?? ''}: {formatTemp(dw.temp_min)} až {formatTemp(dw.temp_max)}"
          >
            <Icon name={dw.icon ?? "cloudy"} size="sm" />
            <span>{formatTemp(dw.temp_min)}/{formatTemp(dw.temp_max)}</span>
            {#if typeof dw.precip_prob === "number" && dw.precip_prob >= 25}
              <span class="dc-rain">{Math.round(dw.precip_prob)}%</span>
            {/if}
          </div>
        {/if}
      </header>

      {#if !hasAnything}
        <p class="dc-empty">Volný den bez výuky a akcí.</p>
      {:else}
        {#if card.bannerEvents.length > 0}
          <div class="dc-banners">
            {#each card.bannerEvents as bItem (`${bItem.kind}-${bItem.event.id}`)}
              <button
                type="button"
                class="dc-banner-pill is-{bItem.kind}"
                onclick={() => inspectUnified(bItem)}
              >
                <span class="dc-banner-kind">{bItem.kind === "school" ? "Škola" : "Rodina"} · {formatEventSpanLabel(bItem.event)}</span>
                <span class="dc-banner-name">{bItem.event.title}</span>
              </button>
            {/each}
          </div>
        {/if}

        {#if card.beforeSchoolEvents.length > 0}
          <div class="dc-band">
            <div class="dc-band-head">
              <span class="dc-band-title">Před školou</span>
            </div>
            <div class="dc-ev-list">
              {#each card.beforeSchoolEvents as entry (`${entry.item.kind}-${entry.item.event.id}`)}
                {@render eventCardItem(entry)}
              {/each}
            </div>
          </div>
        {/if}

        {#if card.lessons.length > 0}
          <div class="dc-band">
            <div class="dc-band-head">
              <span class="dc-band-title">Škola</span>
              {#if card.pickupTime}
                <span class="badge badge-accent">Vyzvednutí {card.pickupTime}</span>
              {/if}
            </div>

            {#if card.duringSchoolEvents.length > 0}
              <div class="dc-ev-list">
                {#each card.duringSchoolEvents as entry (`${entry.item.kind}-${entry.item.event.id}`)}
                  {@render eventCardItem(entry)}
                {/each}
              </div>
            {/if}

            <ol class="dc-lesson-list">
              {#each card.lessons as { lesson, periodNum }}
                <li
                  class="dc-lesson {lesson.is_cancelled ? 'is-cancelled' : lesson.is_changed ? 'is-changed' : ''}"
                >
                  <div class="dc-lesson-row">
                    <span class="dc-lesson-slot">
                      {periodNum ? `${periodNum}.` : "•"}
                      <span class="dc-lesson-time">{formatTimeOnly(lesson.start)}</span>
                    </span>
                    <button
                      type="button"
                      class="dc-lesson-subj"
                      onclick={() => onInspect({ kind: "lesson", lesson, periodNum })}
                    >
                      {lesson.subject}
                    </button>
                    <span class="dc-lesson-badges">
                      {#if lesson.is_cancelled}
                        <span class="badge badge-danger">Zrušeno</span>
                      {:else if lesson.is_changed}
                        <span class="badge badge-warn">Změna</span>
                      {/if}
                      {#if lesson.room}
                        <span class="dc-room">{lesson.room}</span>
                      {/if}
                    </span>
                  </div>
                  {#if lesson.note && lesson.note.trim()}
                    <div class="dc-lesson-note">{lesson.note.trim()}</div>
                  {/if}
                </li>
              {/each}
            </ol>
          </div>
        {/if}

        {#if card.afterSchoolEvents.length > 0}
          <div class="dc-band">
            <div class="dc-band-head">
              <span class="dc-band-title">
                {card.lessons.length > 0 ? "Po škole & večer" : "Události dne"}
              </span>
            </div>
            <div class="dc-ev-list">
              {#each card.afterSchoolEvents as entry (`${entry.item.kind}-${entry.item.event.id}`)}
                {@render eventCardItem(entry)}
              {/each}
            </div>
          </div>
        {/if}
      {/if}
    </article>
  {/each}
</div>

{#if !showWeekends && weekendEvents.length > 0}
  <div class="dc-weekend-strip">
    <div class="dc-weekend-head">
      <strong>Víkend (So–Ne) · {weekendEvents.length} {weekendEvents.length === 1 ? "událost" : weekendEvents.length <= 4 ? "události" : "událostí"}</strong>
      <button type="button" class="btn-chip" onclick={onToggleWeekends}>
        Zobrazit Po–Ne →
      </button>
    </div>
    <div class="dc-weekend-chips">
      {#each weekendEvents as item (`${item.kind}-${item.event.id}`)}
        {@const d = parseIsoDateOnly(item.event.start.slice(0, 10))}
        <button
          type="button"
          class="dc-wknd-chip is-{item.kind}"
          onclick={() => inspectUnified(item)}
        >
          <span class="dc-wknd-day">{WEEKDAYS_SHORT_CS[csWeekdayIndex(d)]} {d.getDate()}.{d.getMonth() + 1}.</span>
          <span class="dc-wknd-time">{formatEventSpanLabel(item.event)}</span>
          <span class="dc-wknd-title">{item.event.title}</span>
        </button>
      {/each}
    </div>
  </div>
{/if}

<style>
  .dc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 255px), 1fr));
    gap: 0.85rem;
    align-items: start;
  }

  .dc-card {
    border: 1px solid var(--border);
    border-radius: 14px;
    background: color-mix(in oklab, var(--surface-alt) 25%, var(--surface));
    padding: 0.8rem 0.85rem;
    display: grid;
    gap: 0.65rem;
    min-inline-size: 0;
  }

  .dc-card.is-today {
    border-color: color-mix(in oklab, var(--accent) 52%, var(--border));
    background: color-mix(in oklab, var(--accent-soft) 28%, var(--surface));
  }

  .dc-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.35rem 0.5rem;
    padding-block-end: 0.45rem;
    border-block-end: 1px solid var(--border);
  }

  .dc-head-day {
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }

  .dc-head-day h3 {
    margin: 0;
    font-size: 0.98rem;
    font-weight: 700;
  }

  .dc-head-day h3 span {
    font-weight: 500;
    color: var(--muted);
    font-size: 0.86rem;
  }

  .dc-weather {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0.12rem 0.42rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface);
    font-size: 0.74rem;
    font-weight: 600;
  }

  .dc-rain {
    color: var(--ic-rain);
  }

  .dc-empty {
    margin: 0;
    font-size: 0.84rem;
    color: var(--muted);
  }

  .dc-banners {
    display: grid;
    gap: 0.35rem;
  }

  .dc-banner-pill {
    display: grid;
    gap: 0.08rem;
    padding: 0.36rem 0.55rem;
    border-radius: 9px;
    border: 1px solid transparent;
    font: inherit;
    text-align: start;
    cursor: pointer;
  }

  .dc-banner-pill.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .dc-banner-pill.is-family {
    background: color-mix(in oklab, var(--honey-soft) 84%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 42%, var(--border));
    color: var(--text);
  }

  .dc-banner-pill:hover,
  .dc-banner-pill:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .dc-banner-kind {
    font-size: 0.7rem;
    font-weight: 700;
    opacity: 0.85;
  }

  .dc-banner-name {
    font-size: 0.82rem;
    font-weight: 700;
  }

  .dc-band {
    display: grid;
    gap: 0.42rem;
  }

  .dc-band-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.35rem;
  }

  .dc-band-title {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }

  .dc-lesson-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.36rem;
  }

  .dc-lesson {
    padding: 0.34rem 0.48rem;
    border-radius: 9px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-inline-start: 3px solid var(--source-school);
    display: grid;
    gap: 0.18rem;
  }

  .dc-lesson.is-changed {
    background: var(--warn-soft);
    border-inline-start-color: var(--warn);
  }

  .dc-lesson.is-cancelled {
    background: var(--danger-soft);
    border-inline-start-color: var(--danger);
  }

  .dc-lesson.is-cancelled .dc-lesson-subj {
    text-decoration: line-through;
  }

  .dc-lesson-row {
    display: flex;
    align-items: baseline;
    gap: 0.35rem;
    min-inline-size: 0;
  }

  .dc-lesson-slot {
    font-size: 0.74rem;
    font-weight: 700;
    color: var(--muted);
    white-space: nowrap;
    flex-shrink: 0;
  }

  .dc-lesson-time {
    font-weight: 500;
    margin-inline-start: 0.14rem;
  }

  .dc-lesson-subj {
    border: 0;
    padding: 0;
    background: transparent;
    color: inherit;
    font: inherit;
    font-size: 0.84rem;
    font-weight: 700;
    text-align: start;
    cursor: pointer;
    flex: 1 1 auto;
    min-inline-size: 0;
  }

  .dc-lesson-subj:hover,
  .dc-lesson-subj:focus-visible {
    color: var(--accent);
    text-decoration: underline;
  }

  .dc-lesson-badges {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    flex-shrink: 0;
  }

  .dc-room {
    font-size: 0.72rem;
    color: var(--muted);
  }

  .dc-lesson-note {
    font-size: 0.77rem;
    line-height: 1.35;
    color: var(--text);
    opacity: 0.9;
    padding-inline-start: 0.45rem;
    border-inline-start: 2px solid var(--accent);
  }

  .dc-ev-list {
    display: grid;
    gap: 0.38rem;
  }

  .dc-ev {
    padding: 0.42rem 0.54rem;
    border-radius: 10px;
    border: 1px solid var(--border);
    display: grid;
    gap: 0.2rem;
  }

  .dc-ev.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .dc-ev.is-family {
    background: color-mix(in oklab, var(--honey-soft) 72%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 40%, var(--border));
  }

  .dc-ev-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.3rem;
  }

  .dc-gap-pill {
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--muted);
  }

  .dc-ev-title {
    border: 0;
    padding: 0;
    background: transparent;
    color: inherit;
    font: inherit;
    font-size: 0.85rem;
    font-weight: 700;
    text-align: start;
    line-height: 1.25;
    cursor: pointer;
  }

  .dc-ev-title:hover,
  .dc-ev-title:focus-visible {
    text-decoration: underline;
  }

  .dc-ev-loc {
    font-size: 0.75rem;
    color: var(--muted);
  }

  .dc-ev-links {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
    margin-block-start: 0.1rem;
  }

  .dc-weekend-strip {
    margin-block-start: 0.75rem;
    padding: 0.65rem 0.85rem;
    border-radius: 12px;
    border: 1px solid color-mix(in oklab, var(--honey) 35%, var(--border));
    background: color-mix(in oklab, var(--honey-soft) 45%, var(--surface));
    display: grid;
    gap: 0.45rem;
  }

  .dc-weekend-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.45rem;
    font-size: 0.82rem;
  }

  .dc-weekend-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .dc-wknd-chip {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    padding: 0.28rem 0.58rem;
    border-radius: 9px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 0.78rem;
    cursor: pointer;
    text-align: start;
  }

  .dc-wknd-chip.is-school {
    border-color: var(--event-border);
    background: var(--event-bg);
    color: var(--event-text);
  }

  .dc-wknd-chip.is-family {
    border-color: color-mix(in oklab, var(--honey) 42%, var(--border));
  }

  .dc-wknd-chip:hover,
  .dc-wknd-chip:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .dc-wknd-day {
    font-weight: 700;
  }

  .dc-wknd-time {
    color: var(--muted);
    font-size: 0.74rem;
  }

  .dc-wknd-title {
    font-weight: 600;
  }
</style>
