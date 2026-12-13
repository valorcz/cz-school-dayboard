<script lang="ts">
  import {
    buildDayCardModel,
    buildPeriodLookup,
    formatEventSpanLabel,
    type UnifiedCalendarEvent,
  } from "../lib/calendar";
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
  import { deriveKidOutfit, type AdviceSourceMode } from "../lib/outfit";
  import { dashboard } from "../lib/store.svelte";
  import { HOUR_SLOT_LABELS, formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";
  import KidOutfitPanel from "./KidOutfitPanel.svelte";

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

  const ADVICE_STORAGE_KEY = "edookit_weather_advice_mode";

  function loadAdviceMode(): AdviceSourceMode {
    try {
      const raw = localStorage.getItem(ADVICE_STORAGE_KEY);
      if (raw === "alojz" || raw === "local" || raw === "both") return raw;
    } catch {
      // ignore storage access issues
    }
    return "alojz";
  }

  let adviceMode = $state<AdviceSourceMode>(loadAdviceMode());

  function setAdviceMode(next: AdviceSourceMode): void {
    adviceMode = next;
    try {
      localStorage.setItem(ADVICE_STORAGE_KEY, next);
    } catch {
      // ignore storage access issues
    }
  }

  const om = $derived(data?.weather?.open_meteo);
  const cur = $derived(om?.current);
  const alojz = $derived(data?.weather?.alojz);
  const city = $derived(dashboard.cityName || "Počasí");
  const heroWeatherIcon = $derived(
    cur?.icon ?? briefing?.focusWeather?.icon ?? "partly-cloudy",
  );

  const todayOutfit = $derived.by(() => {
    const todayWeather =
      (om?.daily ?? []).find((d) => d.date === dashboard.todayIso) ?? briefing?.focusWeather ?? null;
    const todaySlots =
      om?.hourly_by_date?.[dashboard.todayIso] ?? briefing?.focusHourly ?? [];
    return deriveKidOutfit(todayWeather, todaySlots);
  });

  const focusOutfit = $derived(
    briefing ? deriveKidOutfit(briefing.focusWeather, briefing.focusHourly) : null,
  );

  function combineAndSortEvents(
    schoolEvs: NonNullable<typeof briefing>["todayEvents"],
    familyEvs: NonNullable<typeof briefing>["todayFamilyEvents"],
  ): UnifiedCalendarEvent[] {
    return [
      ...schoolEvs.map((event) => ({ kind: "school" as const, event })),
      ...familyEvs.map((event) => ({ kind: "family" as const, event })),
    ].toSorted(
      (a, b) => a.event.start.localeCompare(b.event.start) || a.event.id.localeCompare(b.event.id),
    );
  }

  const todayCombinedEvents = $derived(
    briefing ? combineAndSortEvents(briefing.todayEvents, briefing.todayFamilyEvents) : [],
  );

  const intermediateTomorrowEvents = $derived(
    briefing && !briefing.isFocusToday && !briefing.isFocusTomorrow
      ? combineAndSortEvents(briefing.tomorrowEvents, briefing.tomorrowFamilyEvents)
      : [],
  );

  const showEarlierDayBlocks = $derived(
    Boolean(
      briefing &&
        !briefing.isFocusToday &&
        (todayCombinedEvents.length > 0 || intermediateTomorrowEvents.length > 0),
    ),
  );

  const periodNumByStart = $derived.by(() => {
    const periods = data?.timetable_history?.periods?.length
      ? data.timetable_history.periods
      : (data?.timetable.periods ?? []);
    return buildPeriodLookup(periods);
  });

  const focusDayCard = $derived.by(() => {
    if (!briefing?.focusDayIso) return null;
    const focusCombined = combineAndSortEvents(briefing.focusEvents, briefing.focusFamilyEvents);
    return buildDayCardModel(
      briefing.focusDayIso,
      briefing.focusLessons,
      focusCombined,
      periodNumByStart,
    );
  });

  const heroStatusLine = $derived.by(() => {
    if (!briefing) return "";
    const count = briefing.activeFocusLessons.length;
    const totalDayEvents = briefing.focusEvents.length + briefing.focusFamilyEvents.length;
    if (count === 0) {
      return totalDayEvents > 0
        ? `${briefing.focusDayTitle} · ${totalDayEvents} akce`
        : "Žádná naplánovaná výuka";
    }
    const span = `${briefing.firstLessonTime}–${briefing.pickupTime}`;
    const famNote =
      briefing.focusFamilyEvents.length > 0 ? ` · ${briefing.focusFamilyEvents.length} rod.` : "";
    if (phase === "afternoon" && briefing.isFocusToday) {
      const rem = briefing.remainingLessonsToday.length;
      if (rem === 0) return `Po vyučování · konec byl ${briefing.pickupTime}${famNote}`;
      return `Výuka ${span} · zbývá ${rem} hod.${famNote}`;
    }
    if (!briefing.isFocusToday && !briefing.isFocusTomorrow && briefing.focusDayIso) {
      return `${formatDayShort(briefing.focusDayIso)}: výuka ${span} · ${count} hod.${famNote}`;
    }
    return `${briefing.isFocusTomorrow ? "Zítra výuka" : "Výuka"} ${span} · ${count} hod.${famNote}`;
  });

  const weatherHeading = $derived.by(() => {
    if (!briefing) return "Oblečení & počasí";
    if (briefing.weatherDateIso === dashboard.todayIso) return "Dnešní počasí & oblečení";
    if (briefing.weatherDateIso === briefing.tomorrowIso) return "Zítra počasí & oblečení";
    return `Počasí · ${formatDayShort(briefing.weatherDateIso)}`;
  });

  const displayTasks = $derived(briefing?.openHomework.slice(0, 3) ?? []);
  const displayEvents = $derived(
    briefing ? briefing.upcomingCombinedEvents.slice(0, Math.max(1, 4 - displayTasks.length)) : [],
  );

  const displayWeatherSlots = $derived.by(() => {
    const slots = briefing?.focusHourly ?? [];
    if (slots.length <= 4) return slots;
    const preferredHours = [7, 13, 16, 19];
    const picked = preferredHours
      .map((h) => slots.find((s) => s.hour === h))
      .filter((s): s is NonNullable<typeof s> => Boolean(s));
    if (picked.length === 4) return picked;
    const step = (slots.length - 1) / 3;
    return [0, 1, 2, 3].map((i) => slots[Math.round(i * step)]).filter(Boolean);
  });
</script>

{#snippet scheduleEventRow(
  item: UnifiedCalendarEvent,
  timeText: string,
  extraTag?: string | null,
  overlapMinutes = 0,
)}
  {@const ev = item.event}
  {@const links = item.kind === "school" && data ? (data.event_links[ev.id] ?? []) : []}
  <div class={item.kind === "school" ? "mini-event-row" : "mini-family-row"}>
    <div class="mini-event-head">
      <span class="badge {item.kind === 'school' ? 'badge-event' : 'badge-family'}">
        {item.kind === "school" ? "Akce" : "Rodina"} · {timeText}
      </span>
      {#if extraTag}
        <span class="badge badge-muted">{extraTag}</span>
      {/if}
      {#if overlapMinutes > 0}
        <span class="badge badge-warn">Překryv {overlapMinutes} min</span>
      {/if}
      <button
        type="button"
        class="inline-jump"
        onclick={() => onJumpToEvent(ev.id)}
      >
        {ev.title}
      </button>
    </div>
    {#if item.kind === "family" && item.event.location}
      <span class="muted">{item.event.location}</span>
    {/if}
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
{/snippet}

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
    <svg class="hero-hills" viewBox="0 0 800 96" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 58 Q210 10 430 46 T800 32 L800 96 L0 96 Z" class="hill-back" />
      <path d="M0 72 Q270 36 540 62 T800 54 L800 96 L0 96 Z" class="hill-front" />
    </svg>

    <svg class="hero-celestial" viewBox="0 0 180 180" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      {#if phase === "morning"}
        <circle cx="110" cy="68" r="52" class="sky-halo" />
        <circle cx="110" cy="68" r="30" class="sky-orb" />
        <g class="sky-rays" stroke-linecap="round" stroke-width="3.5">
          <line x1="110" y1="22" x2="110" y2="31" />
          <line x1="110" y1="105" x2="110" y2="114" />
          <line x1="64" y1="68" x2="73" y2="68" />
          <line x1="147" y1="68" x2="156" y2="68" />
          <line x1="77.5" y1="35.5" x2="83.9" y2="41.9" />
          <line x1="136.1" y1="94.1" x2="142.5" y2="100.5" />
          <line x1="142.5" y1="35.5" x2="136.1" y2="41.9" />
          <line x1="83.9" y1="94.1" x2="77.5" y2="100.5" />
        </g>
      {:else if phase === "afternoon"}
        <circle cx="122" cy="56" r="28" class="sky-orb" />
        <circle cx="122" cy="56" r="44" class="sky-halo" />
        <g class="sky-cloud">
          <circle cx="72" cy="86" r="18" />
          <circle cx="96" cy="76" r="23" />
          <circle cx="120" cy="88" r="16" />
          <rect x="54" y="84" width="82" height="20" rx="10" />
        </g>
      {:else}
        <defs>
          <mask id="hero-moon-mask">
            <rect width="180" height="180" fill="black" />
            <circle cx="114" cy="64" r="30" fill="white" />
            <circle cx="127" cy="54" r="25" fill="black" />
          </mask>
        </defs>
        <circle cx="112" cy="66" r="46" class="sky-halo" />
        <circle cx="114" cy="64" r="30" class="sky-orb" mask="url(#hero-moon-mask)" />
        <path d="M52 38 L54.5 44.5 L61 47 L54.5 49.5 L52 56 L49.5 49.5 L43 47 L49.5 44.5 Z" class="sky-star" />
        <path d="M150 96 L151.8 100.2 L156 102 L151.8 103.8 L150 108 L148.2 103.8 L144 102 L148.2 100.2 Z" class="sky-star" />
        <circle cx="74" cy="96" r="2.2" class="sky-star" />
        <circle cx="152" cy="36" r="2.5" class="sky-star" />
        <circle cx="34" cy="74" r="1.8" class="sky-star" />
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
      <div class="hero-weather-summary">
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
      </div>

      {#if alojz?.primary_text || todayOutfit}
        {@const hasBothAdvice = Boolean(alojz?.primary_text && todayOutfit)}
        <div class="alojz-bubble">
          <div class="alojz-head">
            <span class="alojz-title">
              <Icon name="alojz" size="xs" />
              {#if adviceMode === "local" || !alojz?.primary_text}
                Místní rada:
              {:else if adviceMode === "both"}
                Alojz & místní rada
              {:else}
                {alojz.primary_label || "Alojz radí:"}
              {/if}
            </span>

            <div class="alojz-head-right">
              {#if hasBothAdvice}
                <div class="advice-switch" role="group" aria-label="Zdroj rady k oblečení">
                  <button
                    type="button"
                    class="advice-btn {adviceMode === 'alojz' ? 'is-active' : ''}"
                    aria-pressed={adviceMode === "alojz"}
                    onclick={() => setAdviceMode("alojz")}
                  >
                    Alojz
                  </button>
                  <button
                    type="button"
                    class="advice-btn {adviceMode === 'local' ? 'is-active' : ''}"
                    aria-pressed={adviceMode === "local"}
                    onclick={() => setAdviceMode("local")}
                  >
                    Lokální
                  </button>
                  <button
                    type="button"
                    class="advice-btn {adviceMode === 'both' ? 'is-active' : ''}"
                    aria-pressed={adviceMode === "both"}
                    onclick={() => setAdviceMode("both")}
                  >
                    Oba
                  </button>
                </div>
              {/if}

              {#if alojz?.primary_text && adviceMode !== "local"}
                <a
                  href={alojz.source_url || "https://alojz.cz"}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  alojz.cz ↗
                </a>
              {/if}
            </div>
          </div>

          {#if adviceMode === "both" && alojz?.primary_text && todayOutfit}
            <div class="advice-compare">
              <p class="alojz-text"><strong>Alojz:</strong> {alojz.primary_text}</p>
              <p class="alojz-text is-local"><strong>Lokálně:</strong> {todayOutfit.localSummary}</p>
            </div>
          {:else if adviceMode === "local" && todayOutfit}
            <p class="alojz-text">{todayOutfit.localSummary}</p>
          {:else if alojz?.primary_text}
            <p class="alojz-text">{alojz.primary_text}</p>
          {:else if todayOutfit}
            <p class="alojz-text">{todayOutfit.localSummary}</p>
          {/if}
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
              {showEarlierDayBlocks ? "Nejbližší program" : briefing.focusDayTitle}
            </h2>
            <div class="section-head-right">
              {#if !showEarlierDayBlocks && briefing.pickupTime}
                <span class="badge badge-accent">Vyzvednutí {briefing.pickupTime}</span>
              {/if}
              <span class="source-pill">
                <span class="source-dot" aria-hidden="true"></span>
                {dashboard.schoolLabel}
              </span>
            </div>
          </div>

          {#if !briefing.isFocusToday && todayCombinedEvents.length > 0}
            <div class="day-segment is-today-seg">
              <div class="day-segment-head">
                <strong>Dnes · {formatDayShort(dashboard.todayIso)}</strong>
                <span class="badge badge-today">Dnes</span>
              </div>
              <div class="mini-event-stack">
                {#each todayCombinedEvents as item (`today-${item.kind}-${item.event.id}`)}
                  {@render scheduleEventRow(item, formatEventSpanLabel(item.event))}
                {/each}
              </div>
            </div>
          {/if}

          {#if intermediateTomorrowEvents.length > 0}
            <div class="day-segment">
              <div class="day-segment-head">
                <strong>Zítra · {formatDayShort(briefing.tomorrowIso)}</strong>
              </div>
              <div class="mini-event-stack">
                {#each intermediateTomorrowEvents as item (`tmrw-${item.kind}-${item.event.id}`)}
                  {@render scheduleEventRow(item, formatEventSpanLabel(item.event))}
                {/each}
              </div>
            </div>
          {/if}

          {#if focusDayCard}
            {@const hasFocusItems =
              focusDayCard.bannerEvents.length > 0 ||
              focusDayCard.beforeSchoolEvents.length > 0 ||
              focusDayCard.lessons.length > 0 ||
              focusDayCard.duringSchoolEvents.length > 0 ||
              focusDayCard.afterSchoolEvents.length > 0}
            <div class={showEarlierDayBlocks ? "day-segment" : "focus-day-body"}>
              {#if showEarlierDayBlocks}
                <div class="day-segment-head">
                  <strong>{briefing.focusDayTitle}</strong>
                  {#if briefing.pickupTime}
                    <span class="badge badge-accent">Vyzvednutí {briefing.pickupTime}</span>
                  {/if}
                </div>
              {/if}

              {#if !hasFocusItems}
                <p class="empty-state">Pro tento den nejsou v rozvrhu žádné hodiny.</p>
              {:else}
                {#if focusDayCard.bannerEvents.length > 0}
                  <div class="mini-event-stack">
                    {#each focusDayCard.bannerEvents as item (`ban-${item.kind}-${item.event.id}`)}
                      {@render scheduleEventRow(item, formatEventSpanLabel(item.event))}
                    {/each}
                  </div>
                {/if}

                {#if focusDayCard.beforeSchoolEvents.length > 0}
                  <div class="mini-event-stack">
                    <div class="sub-band-label">Před školou</div>
                    {#each focusDayCard.beforeSchoolEvents as entry (`pre-${entry.item.kind}-${entry.item.event.id}`)}
                      {@render scheduleEventRow(entry.item, entry.timeLabel, null, entry.overlapMinutes)}
                    {/each}
                  </div>
                {/if}

                {#if focusDayCard.lessons.length > 0}
                  {#if focusDayCard.duringSchoolEvents.length > 0}
                    <div class="mini-event-stack">
                      {#each focusDayCard.duringSchoolEvents as entry (`dur-${entry.item.kind}-${entry.item.event.id}`)}
                        {@render scheduleEventRow(
                          entry.item,
                          entry.timeLabel,
                          "Během výuky",
                          entry.overlapMinutes,
                        )}
                      {/each}
                    </div>
                  {/if}

                  <ol class="lesson-mini-list">
                    {#each focusDayCard.lessons as { lesson }}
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
                {/if}

                {#if focusDayCard.afterSchoolEvents.length > 0}
                  <div class="mini-event-stack">
                    {#if focusDayCard.lessons.length > 0}
                      <div class="sub-band-label">Po škole & večer</div>
                    {/if}
                    {#each focusDayCard.afterSchoolEvents as entry (`post-${entry.item.kind}-${entry.item.event.id}`)}
                      {@render scheduleEventRow(entry.item, entry.timeLabel, null, entry.overlapMinutes)}
                    {/each}
                  </div>
                {/if}
              {/if}
            </div>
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
              {weatherHeading}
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

          {#if briefing.focusWeather}
            <div class="weather-meta-strip">
              {#if typeof briefing.focusWeather.feels_min === "number" || typeof briefing.focusWeather.feels_max === "number"}
                <span>
                  Pocitově {formatTemp(briefing.focusWeather.feels_min)} až {formatTemp(briefing.focusWeather.feels_max)}
                </span>
              {/if}
              {#if typeof briefing.focusWeather.wind_max_kmh === "number"}
                <span>
                  <Icon name="wind" size="xs" />
                  Vítr max {Math.round(briefing.focusWeather.wind_max_kmh)}&nbsp;km/h
                </span>
              {/if}
              {#if typeof briefing.focusWeather.precip_prob === "number"}
                <span>
                  <Icon name="droplet" size="xs" />
                  Srážky {Math.round(briefing.focusWeather.precip_prob)}&nbsp;%
                </span>
              {/if}
              {#if briefing.focusWeather.sunrise && briefing.focusWeather.sunset}
                <span>
                  <Icon name="sunrise" size="xs" />
                  {formatTimeOnly(briefing.focusWeather.sunrise)}–{formatTimeOnly(briefing.focusWeather.sunset)}
                </span>
              {/if}
            </div>
          {/if}

          {#if focusOutfit}
            <KidOutfitPanel plan={focusOutfit} dayKey={briefing.weatherDateIso} />
          {:else if briefing.packingHints.length > 0}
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
                {@const rainPct = typeof slot.precip_prob === "number" ? Math.round(slot.precip_prob) : 0}
                <div class="mini-slot">
                  <div class="mini-slot-top">
                    <span class="mini-slot-label">
                      {HOUR_SLOT_LABELS[slot.hour] ?? `${String(slot.hour).padStart(2, "0")}:00`}
                    </span>
                    <span class="mini-slot-clock">{String(slot.hour).padStart(2, "0")}:00</span>
                  </div>
                  <Icon name={slot.icon ?? "cloudy"} size="lg" />
                  <strong class="mini-slot-temp font-display">{formatTemp(slot.temp)}</strong>
                  {#if slot.label}
                    <span class="mini-slot-cond" title={slot.label}>{slot.label}</span>
                  {/if}
                  <span class="mini-slot-rain {rainPct >= 25 ? 'is-wet' : ''}">
                    <Icon name="droplet" size="xs" />
                    {rainPct}%
                  </span>
                </div>
              {/each}
            </div>
          {:else}
            <p class="empty-state">Hodinová předpověď není dostupná.</p>
          {/if}

          {#if briefing.weatherDateIso !== dashboard.todayIso && (alojz?.secondary_text || focusOutfit)}
            {@const canUseAlojzDay2 =
              briefing.weatherDateIso === briefing.tomorrowIso && Boolean(alojz?.secondary_text)}
            <div class="alojz-mini">
              <div class="alojz-mini-head">
                <Icon name="alojz" size="xs" />
                <span>
                  {#if adviceMode === "both" && canUseAlojzDay2 && focusOutfit}
                    Alojz & místní rada
                  {:else if adviceMode === "local" || !canUseAlojzDay2}
                    Místní rada · {formatDayShort(briefing.weatherDateIso)}
                  {:else}
                    {alojz?.secondary_label || "Alojz na zítra:"}
                  {/if}
                </span>
              </div>
              {#if adviceMode === "both" && canUseAlojzDay2 && focusOutfit}
                <p><strong>Alojz:</strong> {alojz?.secondary_text}</p>
                <p><strong>Lokálně:</strong> {focusOutfit.localSummary}</p>
              {:else if adviceMode === "local" || !canUseAlojzDay2}
                {#if focusOutfit}
                  <p>{focusOutfit.localSummary}</p>
                {/if}
              {:else if alojz?.secondary_text}
                <p>{alojz.secondary_text}</p>
              {/if}
            </div>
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

              {#each displayEvents as item}
                {@const ev = item.event}
                {@const rel = relativeDateBadge(ev.start, dashboard.todayIso, ev.end)}
                <div class="compact-row">
                  <div class="compact-meta">
                    {#if item.kind === "family"}
                      <span class="badge badge-family">Rodina</span>
                    {:else}
                      <span class="badge badge-event">Akce</span>
                    {/if}
                    {#if rel}
                      <span class="badge badge-{rel.kind}">{rel.text}</span>
                    {:else}
                      <span class="muted">{formatDayShort(ev.start)}</span>
                    {/if}
                    <span class="muted">{eventTimeLabel(ev)}</span>
                  </div>
                  <button
                    type="button"
                    class="inline-jump"
                    onclick={() => onJumpToEvent(ev.id)}
                  >
                    {ev.title}
                  </button>
                  {#if item.kind === "family" && item.event.location}
                    <span class="muted">{item.event.location}</span>
                  {/if}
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
    --hero-tint-a: color-mix(in oklab, #fde6b8 48%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--accent-soft) 55%, var(--surface));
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
    background: linear-gradient(135deg, var(--hero-tint-a), var(--surface) 58%, var(--hero-tint-b));
  }

  .now-hero.phase-morning {
    --hero-tint-a: color-mix(in oklab, #fde6b8 48%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--accent-soft) 55%, var(--surface));
  }

  .now-hero.phase-afternoon {
    --hero-tint-a: color-mix(in oklab, var(--accent-soft) 65%, var(--surface));
    --hero-tint-b: color-mix(in oklab, #fef2dc 44%, var(--surface));
  }

  .now-hero.phase-evening,
  .now-hero.phase-night {
    --hero-tint-a: color-mix(in oklab, #d9def2 44%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--accent-soft) 45%, var(--surface));
  }

  @media (prefers-color-scheme: dark) {
    :global(:root:not([data-theme="light"])) .now-hero.phase-morning {
      --hero-tint-a: color-mix(in oklab, var(--honey) 16%, var(--surface));
      --hero-tint-b: color-mix(in oklab, var(--accent) 14%, var(--surface));
    }

    :global(:root:not([data-theme="light"])) .now-hero.phase-afternoon {
      --hero-tint-a: color-mix(in oklab, var(--accent) 18%, var(--surface));
      --hero-tint-b: color-mix(in oklab, var(--honey) 12%, var(--surface));
    }

    :global(:root:not([data-theme="light"])) .now-hero.phase-evening,
    :global(:root:not([data-theme="light"])) .now-hero.phase-night {
      --hero-tint-a: color-mix(in oklab, #475569 30%, var(--surface));
      --hero-tint-b: color-mix(in oklab, var(--accent) 14%, var(--surface));
    }
  }

  :global(:root[data-theme="dark"]) .now-hero.phase-morning {
    --hero-tint-a: color-mix(in oklab, var(--honey) 16%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--accent) 14%, var(--surface));
  }

  :global(:root[data-theme="dark"]) .now-hero.phase-afternoon {
    --hero-tint-a: color-mix(in oklab, var(--accent) 18%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--honey) 12%, var(--surface));
  }

  :global(:root[data-theme="dark"]) .now-hero.phase-evening,
  :global(:root[data-theme="dark"]) .now-hero.phase-night {
    --hero-tint-a: color-mix(in oklab, #475569 30%, var(--surface));
    --hero-tint-b: color-mix(in oklab, var(--accent) 14%, var(--surface));
  }

  .hero-hills {
    position: absolute;
    inset-block-end: 0;
    inset-inline: 0;
    inline-size: 100%;
    block-size: 46%;
    pointer-events: none;
    z-index: 0;
    opacity: 0.55;
  }

  .hero-celestial {
    position: absolute;
    inset-block-start: -0.2rem;
    inset-inline-end: 0.6rem;
    inline-size: clamp(128px, 16vw, 172px);
    aspect-ratio: 1;
    pointer-events: none;
    z-index: 0;
    opacity: 0.72;
  }

  .sky-orb {
    fill: color-mix(in oklab, var(--ic-sun) 34%, transparent);
  }

  .sky-halo {
    fill: color-mix(in oklab, var(--ic-sun) 12%, transparent);
  }

  .sky-rays {
    stroke: color-mix(in oklab, var(--ic-warm) 38%, transparent);
  }

  .sky-cloud {
    fill: color-mix(in oklab, var(--surface) 74%, transparent);
  }

  .sky-star {
    fill: color-mix(in oklab, var(--ic-sun) 62%, transparent);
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
    gap: 0.6rem;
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

  .hero-weather-summary {
    padding: 0.65rem 0.85rem;
    border-radius: 14px;
    background: color-mix(in oklab, var(--surface) 76%, transparent);
    border: 1px solid color-mix(in oklab, var(--border) 82%, transparent);
    backdrop-filter: blur(6px);
  }

  .hero-weather-top {
    display: flex;
    align-items: center;
    gap: 0.85rem;
  }

  .hero-weather-stats {
    display: grid;
    gap: 0.16rem;
    min-inline-size: 0;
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
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem 0.5rem;
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--accent);
  }

  .alojz-head-right {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }

  .advice-switch {
    display: inline-flex;
    padding: 0.12rem;
    border-radius: 999px;
    background: var(--surface-alt);
    border: 1px solid var(--border);
  }

  .advice-btn {
    border: 0;
    background: transparent;
    color: var(--muted);
    font: inherit;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 0.12rem 0.44rem;
    border-radius: 999px;
    cursor: pointer;
  }

  .advice-btn:hover {
    color: var(--text);
  }

  .advice-btn.is-active {
    background: var(--surface);
    color: var(--accent);
    box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
  }

  .advice-compare {
    display: grid;
    gap: 0.3rem;
  }

  .alojz-text.is-local {
    padding-block-start: 0.25rem;
    border-block-start: 1px dashed var(--border);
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

  .day-segment {
    padding: 0.65rem 0.75rem;
    border-radius: 13px;
    border: 1px solid var(--border);
    background: color-mix(in oklab, var(--surface-alt) 26%, var(--surface));
    display: grid;
    gap: 0.55rem;
  }

  .day-segment.is-today-seg {
    border-color: color-mix(in oklab, var(--honey) 45%, var(--border));
    background: color-mix(in oklab, var(--honey-soft) 32%, var(--surface));
  }

  .day-segment-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem;
    font-size: 0.88rem;
  }

  .focus-day-body {
    display: grid;
    gap: 0.65rem;
  }

  .sub-band-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }

  .mini-event-stack {
    display: grid;
    gap: 0.42rem;
  }

  .mini-event-row {
    padding: 0.55rem 0.72rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--event-bg) 55%, var(--surface));
    border: 1px solid var(--event-border);
    display: grid;
    gap: 0.28rem;
  }

  .mini-family-row {
    padding: 0.55rem 0.72rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--honey-soft) 72%, var(--surface));
    border: 1px solid color-mix(in oklab, var(--honey) 38%, var(--border));
    display: grid;
    gap: 0.22rem;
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

  /* Weather card */
  .weather-meta-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem 0.8rem;
    font-size: 0.78rem;
    color: var(--muted);
    padding: 0.38rem 0.62rem;
    border-radius: 10px;
    background: color-mix(in oklab, var(--surface-alt) 44%, var(--surface));
    border: 1px solid var(--border);
  }

  .weather-meta-strip span {
    display: inline-flex;
    align-items: center;
    gap: 0.24rem;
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

  .packing-pill.tone-cold {
    background: var(--accent-soft);
    color: var(--accent);
    border-color: color-mix(in oklab, var(--accent) 40%, var(--border));
  }

  .packing-pill.tone-rain {
    background: color-mix(in oklab, var(--ic-rain) 14%, var(--surface));
    color: var(--source-weather);
    border-color: color-mix(in oklab, var(--ic-rain) 36%, var(--border));
  }

  .packing-pill.tone-warm {
    background: var(--warn-soft);
    color: var(--warn);
    border-color: color-mix(in oklab, var(--warn) 40%, var(--border));
  }

  .packing-pill.tone-wind {
    background: color-mix(in oklab, var(--surface-alt) 75%, var(--surface));
    border-color: color-mix(in oklab, var(--accent) 32%, var(--border));
  }

  .packing-pill.tone-mild {
    background: var(--surface-alt);
    color: var(--text);
  }

  .mini-weather-slots {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
    gap: 0.5rem;
  }

  .mini-slot {
    padding: 0.62rem 0.58rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--surface-alt) 48%, var(--surface));
    border: 1px solid var(--border);
    display: grid;
    justify-items: center;
    gap: 0.24rem;
    text-align: center;
    min-inline-size: 0;
  }

  .mini-slot-top {
    display: flex;
    flex-direction: column;
    align-items: center;
    line-height: 1.2;
  }

  .mini-slot-label {
    font-size: 0.74rem;
    color: var(--text);
    font-weight: 700;
  }

  .mini-slot-clock {
    font-size: 0.68rem;
    color: var(--muted);
  }

  .mini-slot-temp {
    font-size: 1.12rem;
    line-height: 1.1;
  }

  .mini-slot-cond {
    font-size: 0.72rem;
    color: var(--muted);
    max-inline-size: 100%;
    white-space: nowrap;
    overflow: clip;
    text-overflow: ellipsis;
  }

  .mini-slot-rain {
    display: inline-flex;
    align-items: center;
    gap: 0.18rem;
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--muted);
  }

  .mini-slot-rain.is-wet {
    color: var(--ic-rain);
  }

  .alojz-mini {
    padding: 0.55rem 0.72rem;
    border-radius: 12px;
    background: color-mix(in oklab, var(--surface-alt) 42%, var(--surface));
    border: 1px solid var(--border);
    display: grid;
    gap: 0.2rem;
  }

  .alojz-mini-head {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--accent);
  }

  .alojz-mini p {
    margin: 0;
    font-size: 0.82rem;
    line-height: 1.4;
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
