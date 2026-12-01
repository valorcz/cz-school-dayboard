<script lang="ts">
  import {
    czechGreeting,
    eventTimeLabel,
    formatAmount,
    formatClock,
    formatDayShort,
    formatLongDate,
    formatTimeOnly,
    parseIsoDateOnly,
    relativeDateBadge,
  } from "../lib/dates";
  import { PHASE_INFO, buildDayBriefing, type DayPhase } from "../lib/dayPhase";
  import { dashboard } from "../lib/store.svelte";
  import { HOUR_SLOT_LABELS, formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";

  interface Props {
    onJumpToMessage: (messageId: number) => void;
    onJumpToEvent: (eventId: string) => void;
  }

  let { onJumpToMessage, onJumpToEvent }: Props = $props();

  const phaseChoices: { id: DayPhase | "auto"; label: string }[] = [
    { id: "auto", label: "Auto" },
    { id: "morning", label: "Ráno" },
    { id: "afternoon", label: "Odpoledne" },
    { id: "evening", label: "Večer" },
  ];

  const data = $derived(dashboard.data);
  const phase = $derived(dashboard.effectivePhase);
  const phaseMeta = $derived(PHASE_INFO[phase]);
  const briefing = $derived(
    data ? buildDayBriefing(data, dashboard.todayIso, dashboard.now, phase) : null,
  );

  const om = $derived(data?.weather?.open_meteo);
  const cur = $derived(om?.current);
  const alojz = $derived(data?.weather?.alojz);
  const city = $derived(dashboard.cityName || "Počasí");
  const heroWeatherIcon = $derived(
    cur?.icon ?? briefing?.focusWeather?.icon ?? "partly-cloudy",
  );

  const heroStatusLine = $derived.by(() => {
    if (!briefing) return "";
    const count = briefing.activeFocusLessons.length;
    if (count === 0) {
      return briefing.focusEvents.length > 0
        ? `${briefing.focusDayTitle} · ${briefing.focusEvents.length} akce`
        : "Žádná naplánovaná výuka";
    }
    const span = `${briefing.firstLessonTime}–${briefing.pickupTime}`;
    if (phase === "afternoon" && briefing.isFocusToday) {
      const rem = briefing.remainingLessonsToday.length;
      if (rem === 0) return `Po vyučování · konec byl ${briefing.pickupTime}`;
      return `Výuka ${span} · zbývá ${rem} hod.`;
    }
    return `${briefing.isFocusTomorrow ? "Zítra výuka" : "Výuka"} ${span} · ${count} hod.`;
  });

  const displayTasks = $derived(briefing?.openHomework.slice(0, 3) ?? []);
  const displayEvents = $derived(
    briefing ? briefing.upcomingEvents.slice(0, Math.max(1, 4 - displayTasks.length)) : [],
  );
  const displayWeatherSlots = $derived.by(() => {
    const slots = briefing?.focusHourly ?? [];
    if (slots.length <= 4) return slots;
    return [slots[0], slots[1], slots[2], slots[slots.length - 1]].filter(Boolean);
  });
</script>

{#if briefing && data}
  {#if briefing.errorsEntries.length > 0}
    <div class="alert-banner" role="status">
      <strong>Upozornění při synchronizaci:</strong>
      <ul>
        {#each briefing.errorsEntries as [section, msg]}
          <li><strong>{section}:</strong> {msg}</li>
        {/each}
      </ul>
    </div>
  {/if}

  <section class="now-hero phase-{phase}" aria-labelledby="now-heading">
    <svg class="hero-backdrop" viewBox="0 0 800 260" preserveAspectRatio="none" aria-hidden="true">
      {#if phase === "morning"}
        <circle cx="670" cy="72" r="46" class="sky-orb" />
        <circle cx="670" cy="72" r="76" class="sky-halo" />
        <path d="M0 220 Q210 155 430 198 T800 182 L800 260 L0 260 Z" class="hill-back" />
        <path d="M0 236 Q270 190 540 222 T800 214 L800 260 L0 260 Z" class="hill-front" />
      {:else if phase === "afternoon"}
        <circle cx="690" cy="64" r="38" class="sky-orb" />
        <path
          d="M520 96 a26 26 0 0 1 48 -10 a20 20 0 0 1 32 14 a16 16 0 0 1 -14 26 h-60 a18 18 0 0 1 -6 -30 z"
          class="sky-cloud"
        />
        <path d="M0 224 Q240 176 480 210 T800 195 L800 260 L0 260 Z" class="hill-back" />
      {:else}
        <path
          d="M685 44 a34 34 0 1 0 38 46 a28 28 0 1 1 -38 -46 z"
          class="sky-orb"
        />
        <circle cx="560" cy="54" r="3" class="sky-star" />
        <circle cx="615" cy="88" r="2.2" class="sky-star" />
        <circle cx="744" cy="46" r="2.5" class="sky-star" />
        <circle cx="490" cy="72" r="2" class="sky-star" />
        <path d="M0 226 Q250 182 510 212 T800 198 L800 260 L0 260 Z" class="hill-back" />
      {/if}
    </svg>

    <div class="hero-main">
      <div class="hero-top-row">
        <span class="phase-pill">
          <Icon name={phase === "evening" || phase === "night" ? "moon" : "sun"} size="xs" />
          {phaseMeta.label}
        </span>

        <div class="phase-switcher" role="group" aria-label="Režim části dne">
          {#each phaseChoices as choice}
            <button
              type="button"
              class="phase-btn {dashboard.phaseOverride === choice.id ? 'is-active' : ''}"
              aria-pressed={dashboard.phaseOverride === choice.id}
              onclick={() => (dashboard.phaseOverride = choice.id)}
            >
              {choice.label}
            </button>
          {/each}
        </div>
      </div>

      <h1 id="now-heading" class="hero-greeting">
        {czechGreeting(dashboard.now.getHours())}
      </h1>

      <div class="hero-clock-row">
        <strong class="hero-clock font-display">{formatClock(dashboard.now)}</strong>
        <div class="hero-date-col">
          <span class="hero-date">{formatLongDate(dashboard.now)}</span>
          <span class="hero-status-chip">
            <Icon name="clock" size="xs" />
            {heroStatusLine}
          </span>
        </div>
      </div>

      <p class="hero-focus-note">{phaseMeta.focusHint}.</p>
    </div>

    <div class="hero-weather-col">
      <div class="hero-weather-top">
        <Icon name={heroWeatherIcon} size="hero" />
        <div class="hero-weather-stats">
          {#if cur}
            <div class="hero-temp-line">
              <strong class="hero-temp font-display">{formatTemp(cur.temp)}</strong>
              <span class="hero-cond">{cur.label ?? ""} · {city}</span>
            </div>
            <div class="hero-meta-line">
              <span>Pocitově {formatTemp(cur.feels_like)}</span>
              {#if typeof cur.wind_kmh === "number"}
                <span>
                  <Icon name="wind" size="xs" />
                  {Math.round(cur.wind_kmh)}&nbsp;km/h
                </span>
              {/if}
              {#if briefing.focusWeather?.sunrise && briefing.focusWeather?.sunset}
                <span>
                  <Icon name="sunrise" size="xs" />
                  {formatTimeOnly(briefing.focusWeather.sunrise)}–{formatTimeOnly(briefing.focusWeather.sunset)}
                </span>
              {/if}
            </div>
          {:else}
            <div class="hero-temp-line">
              <strong class="hero-temp font-display">—</strong>
              <span class="hero-cond">Počasí pro {city} není načteno</span>
            </div>
          {/if}
        </div>
      </div>

      {#if alojz?.primary_text}
        <div class="alojz-bubble">
          <div class="alojz-head">
            <span class="alojz-title">
              <Icon name="alojz" size="xs" />
              {alojz.primary_label || "Alojz radí:"}
            </span>
            <a
              href={alojz.source_url || "https://alojz.cz"}
              target="_blank"
              rel="noopener noreferrer"
            >
              alojz.cz ↗
            </a>
          </div>
          <p class="alojz-text">{alojz.primary_text}</p>
        </div>
      {/if}
    </div>
  </section>

  <div class="now-grid">
    {#each briefing.cardOrder as cardKey (cardKey)}
      {#if cardKey === "schedule"}
        <section class="section-card now-card" aria-labelledby="card-schedule-title">
          <div class="section-head">
            <h2 id="card-schedule-title">
              <Icon name="timetable" />
              {briefing.focusDayTitle}
            </h2>
            <div class="section-head-right">
              {#if briefing.pickupTime}
                <span class="badge badge-accent">Vyzvednutí {briefing.pickupTime}</span>
              {/if}
              <span class="source-pill">
                <span class="source-dot" aria-hidden="true"></span>
                {dashboard.schoolLabel}
              </span>
            </div>
          </div>

          {#if briefing.focusEvents.length > 0}
            <div class="mini-event-stack">
              {#each briefing.focusEvents as ev}
                {@const links = data.event_links[ev.id] ?? []}
                <div class="mini-event-row">
                  <div class="mini-event-head">
                    <span class="badge badge-event">Akce · {eventTimeLabel(ev)}</span>
                    <button
                      type="button"
                      class="inline-jump"
                      onclick={() => onJumpToEvent(ev.id)}
                    >
                      {ev.title}
                    </button>
                  </div>
                  {#if links.length > 0}
                    <div class="item-links">
                      {#each links.slice(0, 2) as link}
                        <a
                          class="msg-link-chip"
                          href="#msg-{link.message_id}"
                          onclick={(e) => {
                            e.preventDefault();
                            onJumpToMessage(link.message_id);
                          }}
                        >
                          ✉ {link.subject}
                        </a>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/each}
            </div>
          {/if}

          {#if briefing.focusLessons.length > 0}
            <ol class="lesson-mini-list">
              {#each briefing.focusLessons as lesson}
                <li
                  class="lesson-mini-item {lesson.is_cancelled
                    ? 'is-cancelled'
                    : lesson.is_changed
                      ? 'is-changed'
                      : ''}"
                >
                  <span class="lesson-mini-time">
                    {formatTimeOnly(lesson.start)}–{formatTimeOnly(lesson.end)}
                  </span>
                  <div class="lesson-mini-main">
                    <strong class="lesson-mini-subj">{lesson.subject}</strong>
                    {#if lesson.note}
                      <span class="lesson-mini-note">{lesson.note}</span>
                    {/if}
                  </div>
                  <span class="lesson-mini-right">
                    {#if lesson.is_cancelled}
                      <span class="badge badge-danger">Zrušeno</span>
                    {:else if lesson.is_changed}
                      <span class="badge badge-warn">Změna</span>
                    {/if}
                    {#if lesson.room}
                      <span class="badge badge-muted">{lesson.room}</span>
                    {/if}
                  </span>
                </li>
              {/each}
            </ol>
          {:else}
            <p class="empty-state">Pro tento den nejsou v rozvrhu žádné hodiny.</p>
          {/if}

          <div class="card-footer">
            <button
              type="button"
              class="btn-chip"
              onclick={() => (dashboard.activeTab = "timetable")}
            >
              Celý týdenní rozvrh →
            </button>
          </div>
        </section>
      {:else if cardKey === "weather"}
        <section class="section-card now-card" aria-labelledby="card-weather-title">
          <div class="section-head">
            <h2 id="card-weather-title">
              <Icon name={briefing.focusWeather?.icon ?? "partly-cloudy"} />
              {briefing.isFocusTomorrow ? "Zítra počasí & oblečení" : "Oblečení & dnešní počasí"}
            </h2>
            <div class="section-head-right">
              {#if briefing.focusWeather}
                <span class="section-sub">
                  {formatTemp(briefing.focusWeather.temp_min)} / {formatTemp(briefing.focusWeather.temp_max)}
                </span>
              {/if}
              <span class="source-pill">
                <span class="source-dot is-weather" aria-hidden="true"></span>
                {city}
              </span>
            </div>
          </div>

          {#if briefing.packingHints.length > 0}
            <div class="packing-list" aria-label="Doporučení co obléct a sbalit">
              {#each briefing.packingHints as hint}
                <span class="packing-pill tone-{hint.tone}">
                  <Icon name={hint.icon} size="xs" />
                  {hint.text}
                </span>
              {/each}
            </div>
          {/if}

          {#if displayWeatherSlots.length > 0}
            <div class="mini-weather-slots">
              {#each displayWeatherSlots as slot}
                <div class="mini-slot">
                  <span class="mini-slot-label">
                    {HOUR_SLOT_LABELS[slot.hour] ?? `${String(slot.hour).padStart(2, "0")}:00`}
                  </span>
                  <Icon name={slot.icon ?? "cloudy"} size="sm" />
                  <strong class="mini-slot-temp">{formatTemp(slot.temp)}</strong>
                  <span class="mini-slot-rain">
                    {typeof slot.precip_prob === "number" ? `${Math.round(slot.precip_prob)}%` : "0%"}
                  </span>
                </div>
              {/each}
            </div>
          {:else}
            <p class="empty-state">Hodinová předpověď není dostupná.</p>
          {/if}

          <div class="card-footer">
            <button
              type="button"
              class="btn-chip"
              onclick={() => (dashboard.activeTab = "timetable")}
            >
              Podrobná předpověď →
            </button>
          </div>
        </section>
      {:else if cardKey === "tasks"}
        <section class="section-card now-card" aria-labelledby="card-tasks-title">
          <div class="section-head">
            <h2 id="card-tasks-title">
              <Icon name="tasks" />
              Úkoly & nejbližší akce
            </h2>
            <div class="section-head-right">
              <span class="section-sub">
                {briefing.openHomework.length} úkolů · {briefing.upcomingExams.length} zkoušení
              </span>
              <span class="source-pill">
                <span class="source-dot" aria-hidden="true"></span>
                {dashboard.schoolLabel}
              </span>
            </div>
          </div>

          {#if displayTasks.length === 0 && displayEvents.length === 0}
            <p class="calm-ok">
              <Icon name="sparkle" size="sm" />
              Vše splněno — žádné otevřené úkoly ani nadcházející akce.
            </p>
          {:else}
            <div class="compact-list">
              {#each displayTasks as hw}
                {@const dueBadge = hw.due ? relativeDateBadge(hw.due, dashboard.todayIso) : null}
                <div class="compact-row">
                  <div class="compact-meta">
                    {#if dueBadge}
                      <span class="badge badge-{dueBadge.kind}">{dueBadge.text}</span>
                    {/if}
                    {#if hw.subject}
                      <span class="badge badge-muted">{hw.subject}</span>
                    {/if}
                  </div>
                  <strong class="compact-title">{hw.title}</strong>
                </div>
              {/each}

              {#each displayEvents as ev}
                {@const rel = relativeDateBadge(ev.start, dashboard.todayIso, ev.end)}
                <div class="compact-row">
                  <div class="compact-meta">
                    <span class="badge badge-event">Akce</span>
                    {#if rel}
                      <span class="badge badge-{rel.kind}">{rel.text}</span>
                    {:else}
                      <span class="muted">{formatDayShort(ev.start)}</span>
                    {/if}
                  </div>
                  <button
                    type="button"
                    class="inline-jump"
                    onclick={() => onJumpToEvent(ev.id)}
                  >
                    {ev.title}
                  </button>
                </div>
              {/each}
            </div>
          {/if}

          <div class="card-footer">
            <button
              type="button"
              class="btn-chip"
              onclick={() => (dashboard.activeTab = "tasks")}
            >
              Všechny úkoly a akce →
            </button>
          </div>
        </section>
      {:else if cardKey === "inbox"}
        <section class="section-card now-card" aria-labelledby="card-inbox-title">
          <div class="section-head">
            <h2 id="card-inbox-title">
              <Icon name="messages" />
              Pozornost rodičů
            </h2>
            <div class="section-head-right">
              {#if briefing.unreadMessages.length > 0}
                <span class="badge badge-danger">{briefing.unreadMessages.length} nepřečt.</span>
              {/if}
              <span class="source-pill">
                <span class="source-dot" aria-hidden="true"></span>
                {dashboard.schoolLabel}
              </span>
            </div>
          </div>

          {#if briefing.unpaidAmount > 0}
            <div class="payment-callout">
              <div>
                <strong>K úhradě ve škole:</strong>
                {formatAmount(briefing.unpaidAmount, data.payments?.currency ?? "CZK")}
              </div>
              <button
                type="button"
                class="btn-chip"
                onclick={() => (dashboard.activeTab = "school")}
              >
                Platby →
              </button>
            </div>
          {/if}

          {#if briefing.highlightMessages.length > 0}
            <div class="compact-list">
              {#each briefing.highlightMessages as msg}
                {@const dt = msg.sent ? parseIsoDateOnly(msg.sent) : null}
                <div class="compact-row {msg.unread ? 'is-unread' : ''}">
                  <div class="compact-meta">
                    {#if msg.unread}
                      <span class="badge badge-danger">Nová</span>
                    {/if}
                    <span class="muted">{msg.sender || "Škola"}</span>
                    {#if dt}
                      <span class="muted">· {dt.getDate()}.{dt.getMonth() + 1}.</span>
                    {/if}
                  </div>
                  <a
                    class="msg-jump-link"
                    href="#msg-{msg.id}"
                    onclick={(e) => {
                      e.preventDefault();
                      onJumpToMessage(msg.id);
                    }}
                  >
                    {msg.subject}
                  </a>
                </div>
              {/each}
            </div>
          {:else}
            <p class="empty-state">Žádné nové zprávy ze školy.</p>
          {/if}

          <div class="card-footer">
            <button
              type="button"
              class="btn-chip"
              onclick={() => (dashboard.activeTab = "messages")}
            >
              Všechny zprávy ({data.inbox.length}) →
            </button>
          </div>
        </section>
      {/if}
    {/each}
  </div>
{/if}

<style>
  .now-hero {
    position: relative;
    overflow: hidden;
    border-radius: calc(var(--radius) + 4px);
    border: 1px solid var(--border);
    padding: 1.3rem 1.4rem;
    box-shadow: var(--shadow-lift);
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 310px), 1fr));
    gap: 1.2rem 1.6rem;
    align-items: center;
  }

  .now-hero.phase-morning {
    background: linear-gradient(
      135deg,
      color-mix(in oklab, #fde6b8 48%, var(--surface)),
      var(--surface) 58%,
      color-mix(in oklab, var(--accent-soft) 55%, var(--surface))
    );
  }

  .now-hero.phase-afternoon {
    background: linear-gradient(
      135deg,
      color-mix(in oklab, var(--accent-soft) 65%, var(--surface)),
      var(--surface) 60%,
      color-mix(in oklab, #fef2dc 40%, var(--surface))
    );
  }

  .now-hero.phase-evening,
  .now-hero.phase-night {
    background: linear-gradient(
      135deg,
      color-mix(in oklab, #d9def2 40%, var(--surface)),
      var(--surface) 58%,
      color-mix(in oklab, var(--accent-soft) 45%, var(--surface))
    );
  }

  .hero-backdrop {
    position: absolute;
    inset: 0;
    inline-size: 100%;
    block-size: 100%;
    pointer-events: none;
    z-index: 0;
    opacity: 0.55;
  }

  .sky-orb {
    fill: color-mix(in oklab, var(--ic-sun) 26%, transparent);
  }

  .sky-halo {
    fill: color-mix(in oklab, var(--ic-sun) 10%, transparent);
  }

  .sky-cloud {
    fill: color-mix(in oklab, var(--surface) 68%, transparent);
  }

  .sky-star {
    fill: color-mix(in oklab, var(--ic-sun) 55%, transparent);
  }

  .hill-back {
    fill: color-mix(in oklab, var(--accent-soft) 55%, transparent);
  }

  .hill-front {
    fill: color-mix(in oklab, var(--surface-alt) 50%, transparent);
  }

  .hero-main,
  .hero-weather-col {
    position: relative;
    z-index: 1;
    display: grid;
    gap: 0.55rem;
  }

  .hero-top-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .phase-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--accent);
  }

  .phase-switcher {
    display: inline-flex;
    flex-wrap: wrap;
    padding: 0.16rem;
    border-radius: 999px;
    background: color-mix(in oklab, var(--surface-alt) 80%, var(--surface));
    border: 1px solid var(--border);
  }

  .phase-btn {
    border: 0;
    background: transparent;
    color: var(--muted);
    font: inherit;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.18rem 0.54rem;
    border-radius: 999px;
    cursor: pointer;
  }

  .phase-btn:hover {
    color: var(--text);
  }

  .phase-btn.is-active {
    background: var(--surface);
    color: var(--accent);
    box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
  }

  .hero-greeting {
    margin: 0;
    font-size: clamp(1.25rem, 2.2vw, 1.55rem);
    font-weight: 600;
    line-height: 1.2;
    letter-spacing: -0.01em;
  }

  .hero-clock-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 0.95rem;
  }

  .hero-clock {
    font-size: clamp(2rem, 4vw, 2.65rem);
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.03em;
  }

  .hero-date-col {
    display: grid;
    gap: 0.28rem;
  }

  .hero-date {
    font-size: 0.98rem;
    font-weight: 600;
  }

  .hero-status-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    width: fit-content;
    padding: 0.2rem 0.62rem;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
    background: color-mix(in oklab, var(--surface) 84%, transparent);
    border: 1px solid var(--border);
  }

  .hero-focus-note {
    margin: 0;
    font-size: 0.86rem;
    color: var(--muted);
  }

  .hero-weather-top {
    display: flex;
    align-items: center;
    gap: 0.85rem;
  }

  .hero-weather-stats {
    display: grid;
    gap: 0.16rem;
  }

  .hero-temp-line {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.45rem;
  }

  .hero-temp {
    font-size: clamp(1.65rem, 3vw, 2.15rem);
    font-weight: 600;
    line-height: 1;
  }

  .hero-cond {
    font-size: 0.92rem;
    font-weight: 600;
  }

  .hero-meta-line {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem 0.7rem;
    font-size: 0.8rem;
    color: var(--muted);
  }

  .hero-meta-line span {
    display: inline-flex;
    align-items: center;
    gap: 0.22rem;
  }

  .alojz-bubble {
    padding: 0.72rem 0.9rem;
    border-radius: 14px;
    background: color-mix(in oklab, var(--surface) 86%, var(--surface-alt));
    border: 1px solid var(--border);
    display: grid;
    gap: 0.24rem;
  }

  .alojz-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--accent);
  }

  .alojz-title {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
  }

  .alojz-head a {
    color: var(--muted);
    font-weight: 600;
    text-decoration: none;
  }

  .alojz-head a:hover {
    color: var(--accent);
    text-decoration: underline;
  }

  .alojz-text {
    margin: 0;
    font-size: 0.88rem;
    line-height: 1.45;
  }

  .now-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
    gap: 1.15rem;
    align-items: stretch;
  }

  .now-card {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  .now-card .section-head {
    margin-block-end: 0;
  }

  .mini-event-stack {
    display: grid;
    gap: 0.45rem;
  }

  .mini-event-row {
    padding: 0.55rem 0.72rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--event-bg) 55%, var(--surface));
    border: 1px solid var(--event-border);
    display: grid;
    gap: 0.28rem;
  }

  .mini-event-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.42rem;
  }

  .lesson-mini-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.38rem;
  }

  .lesson-mini-item {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: start;
    gap: 0.55rem;
    padding: 0.44rem 0.65rem;
    border-radius: 10px;
    background: color-mix(in oklab, var(--surface-alt) 48%, var(--surface));
    border: 1px solid var(--border);
    font-size: 0.87rem;
  }

  .lesson-mini-main {
    min-inline-size: 0;
    display: grid;
    gap: 0.12rem;
  }

  .lesson-mini-note {
    font-size: 0.78rem;
    color: var(--muted);
    line-height: 1.32;
  }

  .lesson-mini-item.is-cancelled {
    background: var(--danger-soft);
    border-color: color-mix(in oklab, var(--danger) 42%, var(--border));
    text-decoration: line-through;
  }

  .lesson-mini-item.is-changed {
    background: var(--warn-soft);
    border-color: color-mix(in oklab, var(--warn) 42%, var(--border));
  }

  .lesson-mini-time {
    font-size: 0.78rem;
    color: var(--muted);
    font-weight: 600;
  }

  .lesson-mini-subj {
    min-inline-size: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .lesson-mini-right {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
  }

  .packing-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.42rem;
  }

  .packing-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    padding: 0.28rem 0.64rem;
    border-radius: 999px;
    font-size: 0.81rem;
    font-weight: 600;
    border: 1px solid var(--border);
    background: var(--surface-alt);
  }

  .packing-pill.tone-warn {
    background: var(--warn-soft);
    color: var(--warn);
    border-color: color-mix(in oklab, var(--warn) 40%, var(--border));
  }

  .packing-pill.tone-accent {
    background: var(--accent-soft);
    color: var(--accent);
    border-color: color-mix(in oklab, var(--accent) 40%, var(--border));
  }

  .mini-weather-slots {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
    gap: 0.5rem;
  }

  .mini-slot {
    padding: 0.58rem 0.62rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--surface-alt) 48%, var(--surface));
    border: 1px solid var(--border);
    display: grid;
    justify-items: center;
    gap: 0.22rem;
    text-align: center;
  }

  .mini-slot-label {
    font-size: 0.74rem;
    color: var(--muted);
    font-weight: 600;
  }

  .mini-slot-temp {
    font-size: 0.98rem;
  }

  .mini-slot-rain {
    font-size: 0.74rem;
    color: var(--muted);
  }

  .calm-ok {
    margin: 0;
    padding: 0.72rem 0.85rem;
    border-radius: 12px;
    background: var(--ok-soft);
    color: var(--ok);
    font-size: 0.88rem;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.45rem;
  }

  .compact-list {
    display: grid;
    gap: 0.5rem;
  }

  .compact-row {
    padding: 0.6rem 0.76rem;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: color-mix(in oklab, var(--surface-alt) 42%, var(--surface));
    display: grid;
    gap: 0.22rem;
  }

  .compact-row.is-unread {
    border-color: color-mix(in oklab, var(--danger) 42%, var(--border));
    background: color-mix(in oklab, var(--danger-soft) 36%, var(--surface));
  }

  .compact-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.78rem;
  }

  .compact-title {
    font-size: 0.92rem;
  }

  .inline-jump {
    border: 0;
    background: transparent;
    padding: 0;
    text-align: start;
    font: inherit;
    font-size: 0.92rem;
    font-weight: 700;
    color: var(--text);
    cursor: pointer;
  }

  .inline-jump:hover,
  .inline-jump:focus-visible {
    color: var(--accent);
    text-decoration: underline;
  }

  .msg-jump-link {
    font-weight: 700;
    font-size: 0.92rem;
    color: var(--text);
    text-decoration: none;
  }

  .msg-jump-link:hover,
  .msg-jump-link:focus-visible {
    color: var(--accent);
    text-decoration: underline;
  }

  .payment-callout {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.62rem 0.8rem;
    border-radius: 12px;
    background: var(--warn-soft);
    border: 1px solid color-mix(in oklab, var(--warn) 48%, var(--border));
    font-size: 0.88rem;
  }

  .card-footer {
    margin-block-start: auto;
    padding-block-start: 0.25rem;
    display: flex;
    justify-content: flex-end;
  }
</style>
