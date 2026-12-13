<script lang="ts">
  import {
    buildPeriodLookup,
    computeWeekTimeBounds,
    formatEventSpanLabel,
    layoutDayBlocks,
    minutesToHhmm,
    packBannerBars,
    timeToMinutes,
    type CalendarInspectItem,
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
    now: Date;
    lessons: Lesson[];
    periods: Period[];
    events: UnifiedCalendarEvent[];
    dailyWeatherMap: Map<string, WeatherDaily>;
    weekendEvents: UnifiedCalendarEvent[];
    showWeekends: boolean;
    onToggleWeekends: () => void;
    onInspect: (item: CalendarInspectItem) => void;
  }

  let {
    weekDays,
    todayIso,
    now,
    lessons,
    periods,
    events,
    dailyWeatherMap,
    weekendEvents,
    showWeekends,
    onToggleWeekends,
    onInspect,
  }: Props = $props();

  const PX_PER_HOUR = 68;
  const data = $derived(dashboard.data);

  const periodNumByStart = $derived(buildPeriodLookup(periods));
  const bannerBars = $derived(packBannerBars(events, weekDays));
  const bounds = $derived(computeWeekTimeBounds(lessons, events));
  const totalCanvasPx = $derived(((bounds.endMin - bounds.startMin) / 60) * PX_PER_HOUR);

  const blocksByDay = $derived.by(() => {
    const map = new Map<string, ReturnType<typeof layoutDayBlocks>>();
    for (const dayIso of weekDays) {
      map.set(dayIso, layoutDayBlocks(dayIso, lessons, events, periodNumByStart));
    }
    return map;
  });

  const periodTicks = $derived.by(() => {
    return periods
      .map((p) => {
        const min = timeToMinutes(p.start);
        return { number: p.number, start: formatTimeOnly(p.start), min };
      })
      .filter((p) => p.min >= bounds.startMin && p.min < bounds.endMin);
  });

  const nowMinutes = $derived(now.getHours() * 60 + now.getMinutes());
  const showNowLine = $derived(
    weekDays.includes(todayIso) && nowMinutes >= bounds.startMin && nowMinutes <= bounds.endMin,
  );

  function minToPx(min: number): number {
    return ((min - bounds.startMin) / 60) * PX_PER_HOUR;
  }

  function inspectUnified(item: UnifiedCalendarEvent): void {
    onInspect(
      item.kind === "school"
        ? { kind: "school-event", event: item.event }
        : { kind: "family-event", event: item.event },
    );
  }
</script>

<div class="wtg-scroll" style="--day-count: {weekDays.length};">
  <div class="wtg-grid">
    <!-- Day header row -->
    <div class="wtg-header-row">
      <div class="wtg-gutter-head" aria-hidden="true">Čas</div>
      {#each weekDays as dayIso (dayIso)}
        {@const d = parseIsoDateOnly(dayIso)}
        {@const dw = dailyWeatherMap.get(dayIso)}
        {@const isToday = dayIso === todayIso}
        <div class="wtg-day-head {isToday ? 'is-today-col' : ''}">
          <div class="wtg-day-title">
            <span class="wtg-wd">{WEEKDAYS_CS[csWeekdayIndex(d)]}</span>
            <span class="wtg-date">{d.getDate()}.{d.getMonth() + 1}.</span>
          </div>
          {#if dw}
            <div
              class="wtg-weather"
              title="{dw.label ?? ''}: {formatTemp(dw.temp_min)} až {formatTemp(dw.temp_max)}{typeof dw.precip_prob === 'number' ? `, srážky ${Math.round(dw.precip_prob)}%` : ''}"
            >
              <Icon name={dw.icon ?? "cloudy"} size="sm" />
              <span>{formatTemp(dw.temp_min)}/{formatTemp(dw.temp_max)}</span>
              {#if typeof dw.precip_prob === "number" && dw.precip_prob >= 25}
                <span class="wtg-rain">{Math.round(dw.precip_prob)}%</span>
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    </div>

    <!-- All-day & multi-day banner row -->
    {#if bannerBars.length > 0}
      <div class="wtg-banner-row">
        <div class="wtg-banner-gutter">Celý den</div>
        <div class="wtg-banner-track">
          {#each weekDays as dayIso, idx (dayIso)}
            <div
              class="wtg-banner-bgcol {dayIso === todayIso ? 'is-today-col' : ''}"
              style="grid-column: {idx + 1}; grid-row: 1 / -1;"
              aria-hidden="true"
            ></div>
          {/each}

          {#each bannerBars as bar (bar.id)}
            <button
              type="button"
              class="wtg-banner-bar is-{bar.item.kind} {bar.continuesBefore ? 'cont-before' : ''} {bar.continuesAfter ? 'cont-after' : ''}"
              style="grid-column: {bar.startCol} / span {bar.spanCols}; grid-row: {bar.row};"
              title="{bar.item.event.title} ({formatEventSpanLabel(bar.item.event)})"
              onclick={() => inspectUnified(bar.item)}
            >
              {#if bar.continuesBefore}
                <span class="wtg-cont" aria-hidden="true">‹</span>
              {/if}
              {#if bar.timeHint}
                <span class="wtg-bar-time">{bar.timeHint}</span>
              {/if}
              <span class="wtg-bar-title">{bar.item.event.title}</span>
              {#if bar.continuesAfter}
                <span class="wtg-cont" aria-hidden="true">›</span>
              {/if}
            </button>
          {/each}
        </div>
      </div>
    {/if}

    <!-- Proportional time body -->
    <div class="wtg-body" style="block-size: {totalCanvasPx}px;">
      <!-- Left time gutter -->
      <div class="wtg-time-gutter" aria-hidden="true">
        {#each bounds.hours as h (h)}
          {@const topPx = minToPx(h * 60)}
          <div
            class="wtg-hour-label {h * 60 === bounds.endMin ? 'is-end' : ''}"
            style="inset-block-start: {topPx}px;"
          >
            {String(h).padStart(2, "0")}:00
          </div>
        {/each}
        {#each periodTicks as tick (tick.number)}
          <div
            class="wtg-period-tick"
            style="inset-block-start: {minToPx(tick.min)}px;"
            title="{tick.number}. hodina ({tick.start})"
          >
            {tick.number}.
          </div>
        {/each}
      </div>

      <!-- Day columns -->
      <div class="wtg-columns">
        {#each weekDays as dayIso (dayIso)}
          {@const dayBlocks = blocksByDay.get(dayIso) ?? []}
          {@const isToday = dayIso === todayIso}
          <div class="wtg-day-col {isToday ? 'is-today-col' : ''}">
            <!-- Hour & half-hour gridlines -->
            {#each bounds.hours as h (h)}
              {#if h * 60 < bounds.endMin}
                <div
                  class="wtg-hour-line"
                  style="inset-block-start: {minToPx(h * 60)}px;"
                  aria-hidden="true"
                ></div>
                <div
                  class="wtg-half-line"
                  style="inset-block-start: {minToPx(h * 60 + 30)}px;"
                  aria-hidden="true"
                ></div>
              {/if}
            {/each}

            {#if isToday && showNowLine}
              <div
                class="wtg-now-line"
                style="inset-block-start: {minToPx(nowMinutes)}px;"
                aria-hidden="true"
              >
                <span class="wtg-now-dot"></span>
              </div>
            {/if}

            {#each dayBlocks as block (block.id)}
              {@const topPx = minToPx(block.startMin)}
              {@const heightPx = Math.max(24, minToPx(block.visualEndMin) - topPx)}
              {@const widthPct = 100 / block.laneCount}
              {@const leftPct = block.lane * widthPct}
              {@const compact = heightPx < 44}

              {#if block.item.kind === "lesson"}
                {@const lesson = block.item.lesson}
                <button
                  type="button"
                  class="wtg-block is-lesson {lesson.is_cancelled ? 'is-cancelled' : lesson.is_changed ? 'is-changed' : ''} {compact ? 'is-compact' : ''}"
                  style="inset-block-start: {topPx}px; block-size: {heightPx}px; inset-inline-start: calc({leftPct}% + 2px); inline-size: calc({widthPct}% - 4px);"
                  title="{lesson.subject} ({minutesToHhmm(block.startMin)}–{minutesToHhmm(block.endMin)}){lesson.note ? ` · ${lesson.note}` : ''}"
                  onclick={() => onInspect(block.item)}
                >
                  <div class="wtg-blk-top">
                    <span class="wtg-blk-subj">{lesson.subject}</span>
                    {#if lesson.room}
                      <span class="wtg-blk-room">{lesson.room}</span>
                    {/if}
                  </div>
                  {#if !compact && (lesson.is_cancelled || lesson.is_changed || lesson.note)}
                    <div class="wtg-blk-meta">
                      {#if lesson.is_cancelled}
                        <span class="wtg-mini-tag is-danger">Zrušeno</span>
                      {:else if lesson.is_changed}
                        <span class="wtg-mini-tag is-warn">Změna</span>
                      {/if}
                      {#if lesson.note}
                        <span class="wtg-blk-note">{lesson.note}</span>
                      {/if}
                    </div>
                  {/if}
                </button>
              {:else if block.item.kind === "school-event"}
                {@const ev = block.item.event}
                {@const linkCount = (data?.event_links[ev.id] ?? []).length}
                <button
                  type="button"
                  class="wtg-block is-school-event {compact ? 'is-compact' : ''}"
                  style="inset-block-start: {topPx}px; block-size: {heightPx}px; inset-inline-start: calc({leftPct}% + 2px); inline-size: calc({widthPct}% - 4px);"
                  title="{ev.title} ({minutesToHhmm(block.startMin)}–{minutesToHhmm(block.endMin)})"
                  onclick={() => onInspect(block.item)}
                >
                  <div class="wtg-blk-top">
                    <span class="wtg-blk-time">{minutesToHhmm(block.startMin)}–{minutesToHhmm(block.endMin)}</span>
                    {#if linkCount > 0}
                      <span class="wtg-blk-link-dot" title="Související zpráva">✉</span>
                    {/if}
                  </div>
                  <div class="wtg-blk-title">{ev.title}</div>
                </button>
              {:else}
                {@const ev = block.item.event}
                <button
                  type="button"
                  class="wtg-block is-family-event {compact ? 'is-compact' : ''}"
                  style="inset-block-start: {topPx}px; block-size: {heightPx}px; inset-inline-start: calc({leftPct}% + 2px); inline-size: calc({widthPct}% - 4px);"
                  title="{ev.title} ({minutesToHhmm(block.startMin)}–{minutesToHhmm(block.endMin)}){ev.location ? ` · ${ev.location}` : ''}"
                  onclick={() => onInspect(block.item)}
                >
                  <div class="wtg-blk-top">
                    <span class="wtg-blk-time">{minutesToHhmm(block.startMin)}–{minutesToHhmm(block.endMin)}</span>
                  </div>
                  <div class="wtg-blk-title">{ev.title}</div>
                  {#if ev.location && heightPx >= 64}
                    <div class="wtg-blk-loc">{ev.location}</div>
                  {/if}
                </button>
              {/if}
            {/each}
          </div>
        {/each}
      </div>
    </div>
  </div>
</div>

{#if !showWeekends && weekendEvents.length > 0}
  <div class="wtg-weekend-strip">
    <div class="wtg-weekend-head">
      <strong>Víkend (So–Ne) · {weekendEvents.length} {weekendEvents.length === 1 ? "událost" : weekendEvents.length <= 4 ? "události" : "událostí"}</strong>
      <button type="button" class="btn-chip" onclick={onToggleWeekends}>
        Zobrazit Po–Ne →
      </button>
    </div>
    <div class="wtg-weekend-chips">
      {#each weekendEvents as item (`${item.kind}-${item.event.id}`)}
        {@const d = parseIsoDateOnly(item.event.start.slice(0, 10))}
        <button
          type="button"
          class="wtg-wknd-chip is-{item.kind}"
          onclick={() => inspectUnified(item)}
        >
          <span class="wtg-wknd-day">{WEEKDAYS_SHORT_CS[csWeekdayIndex(d)]} {d.getDate()}.{d.getMonth() + 1}.</span>
          <span class="wtg-wknd-time">{formatEventSpanLabel(item.event)}</span>
          <span class="wtg-wknd-title">{item.event.title}</span>
        </button>
      {/each}
    </div>
  </div>
{/if}

<style>
  .wtg-scroll {
    overflow: auto;
    max-inline-size: 100%;
    border: 1px solid var(--border);
    border-radius: 13px;
    background: var(--surface);
  }

  .wtg-grid {
    min-inline-size: 640px;
  }

  .wtg-header-row {
    position: sticky;
    inset-block-start: 0;
    z-index: 6;
    display: grid;
    grid-template-columns: 3.9rem repeat(var(--day-count), minmax(0, 1fr));
    background: var(--surface-alt);
    border-block-end: 1px solid var(--border);
  }

  .wtg-gutter-head {
    padding: 0.55rem 0.45rem;
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--muted);
    display: flex;
    align-items: center;
    justify-content: flex-end;
    border-inline-end: 1px solid var(--border);
  }

  .wtg-day-head {
    padding: 0.5rem 0.55rem;
    border-inline-end: 1px solid var(--border);
    display: grid;
    gap: 0.25rem;
    align-content: start;
  }

  .wtg-day-head:last-child {
    border-inline-end: none;
  }

  .wtg-day-head.is-today-col {
    background: var(--accent-soft);
    color: var(--accent);
  }

  .wtg-day-title {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.3rem;
    font-weight: 700;
    font-size: 0.88rem;
  }

  .wtg-date {
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--muted);
  }

  .wtg-day-head.is-today-col .wtg-date {
    color: var(--accent);
    opacity: 0.88;
  }

  .wtg-weather {
    display: inline-flex;
    align-items: center;
    gap: 0.26rem;
    width: fit-content;
    padding: 0.12rem 0.4rem;
    border-radius: 999px;
    background: var(--surface);
    border: 1px solid var(--border);
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--text);
  }

  .wtg-rain {
    color: var(--ic-rain);
  }

  /* Banner row */
  .wtg-banner-row {
    display: grid;
    grid-template-columns: 3.9rem minmax(0, 1fr);
    border-block-end: 1px solid var(--border);
    background: color-mix(in oklab, var(--surface-alt) 35%, var(--surface));
  }

  .wtg-banner-gutter {
    padding: 0.42rem 0.45rem;
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--muted);
    text-align: end;
    border-inline-end: 1px solid var(--border);
    display: flex;
    align-items: flex-start;
    justify-content: flex-end;
  }

  .wtg-banner-track {
    display: grid;
    grid-template-columns: repeat(var(--day-count), minmax(0, 1fr));
    grid-auto-rows: minmax(1.55rem, auto);
    gap: 0.22rem 0;
    padding-block: 0.28rem;
    position: relative;
  }

  .wtg-banner-bgcol {
    border-inline-end: 1px solid color-mix(in oklab, var(--border) 60%, transparent);
    pointer-events: none;
  }

  .wtg-banner-bgcol:nth-child(n) {
    z-index: 0;
  }

  .wtg-banner-bgcol.is-today-col {
    background: color-mix(in srgb, var(--accent-soft) 35%, transparent);
  }

  .wtg-banner-bar {
    position: relative;
    z-index: 1;
    margin-inline: 0.2rem;
    padding: 0.18rem 0.45rem;
    border-radius: 6px;
    border: 1px solid transparent;
    font: inherit;
    font-size: 0.76rem;
    font-weight: 600;
    text-align: start;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 0.28rem;
    min-inline-size: 0;
    overflow: clip;
  }

  .wtg-banner-bar.cont-before {
    margin-inline-start: 0;
    border-start-start-radius: 2px;
    border-end-start-radius: 2px;
  }

  .wtg-banner-bar.cont-after {
    margin-inline-end: 0;
    border-start-end-radius: 2px;
    border-end-end-radius: 2px;
  }

  .wtg-banner-bar.is-school {
    background: var(--event-bg);
    border-color: var(--event-border);
    color: var(--event-text);
  }

  .wtg-banner-bar.is-family {
    background: color-mix(in oklab, var(--honey-soft) 85%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 45%, var(--border));
    color: var(--text);
  }

  .wtg-banner-bar:hover,
  .wtg-banner-bar:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .wtg-bar-time {
    font-size: 0.7rem;
    font-weight: 700;
    opacity: 0.85;
    flex-shrink: 0;
  }

  .wtg-bar-title {
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
  }

  .wtg-cont {
    font-weight: 700;
    opacity: 0.7;
    flex-shrink: 0;
  }

  /* Time body */
  .wtg-body {
    display: grid;
    grid-template-columns: 3.9rem minmax(0, 1fr);
    position: relative;
  }

  .wtg-time-gutter {
    position: relative;
    border-inline-end: 1px solid var(--border);
    background: var(--surface);
    user-select: none;
  }

  .wtg-hour-label {
    position: absolute;
    inset-inline-end: 0.4rem;
    transform: translateY(-50%);
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--muted);
  }

  .wtg-hour-label.is-end {
    transform: translateY(-100%);
  }

  .wtg-period-tick {
    position: absolute;
    inset-inline-start: 0.28rem;
    transform: translateY(1px);
    font-size: 0.66rem;
    font-weight: 700;
    color: var(--accent);
    opacity: 0.75;
  }

  .wtg-columns {
    display: grid;
    grid-template-columns: repeat(var(--day-count), minmax(0, 1fr));
    position: relative;
  }

  .wtg-day-col {
    position: relative;
    border-inline-end: 1px solid var(--border);
    min-inline-size: 0;
  }

  .wtg-day-col:last-child {
    border-inline-end: none;
  }

  .wtg-day-col.is-today-col {
    background: color-mix(in srgb, var(--accent-soft) 28%, transparent);
  }

  .wtg-hour-line {
    position: absolute;
    inset-inline: 0;
    border-block-start: 1px solid color-mix(in oklab, var(--border) 78%, transparent);
    pointer-events: none;
  }

  .wtg-half-line {
    position: absolute;
    inset-inline: 0;
    border-block-start: 1px dashed color-mix(in oklab, var(--border) 42%, transparent);
    pointer-events: none;
  }

  .wtg-now-line {
    position: absolute;
    inset-inline: 0;
    border-block-start: 2px solid var(--danger);
    z-index: 4;
    pointer-events: none;
  }

  .wtg-now-dot {
    position: absolute;
    inset-block-start: -5px;
    inset-inline-start: -4px;
    inline-size: 8px;
    block-size: 8px;
    border-radius: 999px;
    background: var(--danger);
  }

  .wtg-block {
    position: absolute;
    z-index: 2;
    margin: 0;
    padding: 0.24rem 0.36rem;
    border-radius: 7px;
    border: 1px solid var(--border);
    border-inline-start-width: 3px;
    font: inherit;
    text-align: start;
    cursor: pointer;
    overflow: clip;
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
    box-shadow: 0 1px 2px rgb(0 0 0 / 0.04);
  }

  .wtg-block:hover,
  .wtg-block:focus-visible {
    z-index: 5;
    outline: 2px solid var(--accent);
    outline-offset: 0;
  }

  .wtg-block.is-lesson {
    background: color-mix(in oklab, var(--accent-soft) 68%, var(--surface));
    border-color: color-mix(in oklab, var(--accent) 28%, var(--border));
    border-inline-start-color: var(--source-school);
    color: var(--text);
  }

  .wtg-block.is-lesson.is-changed {
    background: var(--warn-soft);
    border-color: color-mix(in oklab, var(--warn) 40%, var(--border));
    border-inline-start-color: var(--warn);
  }

  .wtg-block.is-lesson.is-cancelled {
    background: var(--danger-soft);
    border-color: color-mix(in oklab, var(--danger) 40%, var(--border));
    border-inline-start-color: var(--danger);
  }

  .wtg-block.is-lesson.is-cancelled .wtg-blk-subj {
    text-decoration: line-through;
  }

  .wtg-block.is-school-event {
    background: var(--event-bg);
    border-color: var(--event-border);
    border-inline-start-color: var(--event-text);
    color: var(--event-text);
  }

  .wtg-block.is-family-event {
    background: color-mix(in oklab, var(--honey-soft) 84%, var(--surface));
    border-color: color-mix(in oklab, var(--honey) 45%, var(--border));
    border-inline-start-color: var(--honey);
    color: var(--text);
  }

  .wtg-blk-top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.22rem;
    min-inline-size: 0;
  }

  .wtg-blk-subj {
    font-size: 0.77rem;
    font-weight: 700;
    line-height: 1.18;
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
  }

  .wtg-blk-room {
    font-size: 0.68rem;
    color: var(--muted);
    flex-shrink: 0;
  }

  .wtg-blk-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.2rem;
    min-inline-size: 0;
  }

  .wtg-mini-tag {
    font-size: 0.64rem;
    font-weight: 700;
    padding: 0.02rem 0.3rem;
    border-radius: 999px;
  }

  .wtg-mini-tag.is-warn {
    background: color-mix(in oklab, var(--warn) 18%, var(--surface));
    color: var(--warn);
  }

  .wtg-mini-tag.is-danger {
    background: color-mix(in oklab, var(--danger) 18%, var(--surface));
    color: var(--danger);
  }

  .wtg-blk-note {
    font-size: 0.7rem;
    line-height: 1.22;
    color: var(--muted);
    display: -webkit-box;
    -webkit-line-clamp: 1;
    -webkit-box-orient: vertical;
    line-clamp: 1;
    overflow: clip;
  }

  .wtg-blk-time {
    font-size: 0.68rem;
    font-weight: 700;
    opacity: 0.85;
    white-space: nowrap;
  }

  .wtg-blk-link-dot {
    font-size: 0.7rem;
    color: var(--accent);
    flex-shrink: 0;
  }

  .wtg-blk-title {
    font-size: 0.76rem;
    font-weight: 700;
    line-height: 1.18;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    line-clamp: 2;
    overflow: clip;
  }

  .wtg-block.is-compact .wtg-blk-title {
    -webkit-line-clamp: 1;
    line-clamp: 1;
  }

  .wtg-blk-loc {
    font-size: 0.68rem;
    color: var(--muted);
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
  }

  /* Weekend strip */
  .wtg-weekend-strip {
    margin-block-start: 0.75rem;
    padding: 0.65rem 0.85rem;
    border-radius: 12px;
    border: 1px solid color-mix(in oklab, var(--honey) 35%, var(--border));
    background: color-mix(in oklab, var(--honey-soft) 45%, var(--surface));
    display: grid;
    gap: 0.45rem;
  }

  .wtg-weekend-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.45rem;
    font-size: 0.82rem;
  }

  .wtg-weekend-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .wtg-wknd-chip {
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

  .wtg-wknd-chip.is-school {
    border-color: var(--event-border);
    background: var(--event-bg);
    color: var(--event-text);
  }

  .wtg-wknd-chip.is-family {
    border-color: color-mix(in oklab, var(--honey) 42%, var(--border));
  }

  .wtg-wknd-chip:hover,
  .wtg-wknd-chip:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .wtg-wknd-day {
    font-weight: 700;
  }

  .wtg-wknd-time {
    color: var(--muted);
    font-size: 0.74rem;
  }

  .wtg-wknd-title {
    font-weight: 600;
  }
</style>
