<script lang="ts">
  import { formatDayShort } from "../lib/dates";
  import { deriveKidOutfit } from "../lib/outfit";
  import { dashboard } from "../lib/store.svelte";
  import { HOUR_SLOT_LABELS, derivePackingHints, formatTemp } from "../lib/weather";
  import Icon from "./Icon.svelte";
  import KidOutfitPanel from "./KidOutfitPanel.svelte";

  const om = $derived(dashboard.data?.weather?.open_meteo);
  const city = $derived(dashboard.cityName);
  const hourlyMap = $derived(om?.hourly_by_date ?? {});
  const dailyList = $derived(om?.daily ?? []);

  const targetDateIso = $derived.by(() => {
    if (hourlyMap[dashboard.todayIso]) return dashboard.todayIso;
    const keys = Object.keys(hourlyMap).sort();
    const upcoming = keys.find((k) => k >= dashboard.todayIso);
    return upcoming ?? keys[keys.length - 1] ?? dashboard.todayIso;
  });

  const dayHours = $derived(hourlyMap[targetDateIso] ?? []);
  const daySummary = $derived(
    dailyList.find((d) => d.date === targetDateIso) ?? dailyList[0] ?? null,
  );
  const hints = $derived(derivePackingHints(daySummary));
  const dayOutfit = $derived(deriveKidOutfit(daySummary, dayHours));
</script>

<section id="pocasi" class="section-card" aria-labelledby="weather-heading">
  <div class="section-head">
    <h2 id="weather-heading">
      <Icon name="partly-cloudy" />
      Dnešní počasí{city ? ` · ${city}` : ""}
    </h2>
    {#if daySummary}
      <span class="section-sub">
        {targetDateIso !== dashboard.todayIso ? `${formatDayShort(targetDateIso)} · ` : ""}
        {formatTemp(daySummary.temp_min)} až {formatTemp(daySummary.temp_max)}
        {#if typeof daySummary.precip_prob === "number"}
          · srážky max {Math.round(daySummary.precip_prob)} %
        {/if}
      </span>
    {/if}
  </div>

  {#if dayHours.length === 0 && !daySummary}
    <p class="empty-state">
      Předpověď počasí zatím není stažená — spusťte <code>make weather</code>.
    </p>
  {:else}
    <div class="weather-grid">
      {#each dayHours as slot}
        <article class="hour-card">
          <div class="hour-top">
            <span class="hour-name">{HOUR_SLOT_LABELS[slot.hour] ?? `${String(slot.hour).padStart(2, "0")}:00`}</span>
            <span class="hour-clock">{String(slot.hour).padStart(2, "0")}:00</span>
          </div>
          <div class="hour-mid">
            <Icon name={slot.icon ?? "cloudy"} size="lg" />
            <strong class="hour-temp">{formatTemp(slot.temp)}</strong>
          </div>
          <div class="hour-cond">{slot.label ?? ""}</div>
          <div class="hour-foot">
            <span>Pocit. {formatTemp(slot.feels_like)}</span>
            <span>
              <Icon name="droplet" size="xs" />
              {typeof slot.precip_prob === "number" ? Math.round(slot.precip_prob) : 0}%
            </span>
            <span>
              <Icon name="wind" size="xs" />
              {typeof slot.wind_kmh === "number" ? `${Math.round(slot.wind_kmh)} km/h` : "-"}
            </span>
          </div>
        </article>
      {/each}
    </div>

    {#if dayOutfit}
      <div class="wt-outfit-wrap">
        <p class="wt-local-summary">{dayOutfit.localSummary}</p>
        <KidOutfitPanel plan={dayOutfit} dayKey={targetDateIso} />
      </div>
    {:else if hints.length > 0}
      <div class="hint-list" aria-label="Doporučení na cestu do školy">
        {#each hints as hint}
          <span class="hint-pill tone-{hint.tone}">
            <Icon name={hint.icon} size="sm" />
            {hint.text}
          </span>
        {/each}
      </div>
    {/if}
  {/if}
</section>

<style>
  .weather-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 0.65rem;
  }

  .hour-card {
    padding: 0.75rem 0.85rem;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: color-mix(in srgb, var(--surface-alt) 40%, var(--surface));
    display: grid;
    gap: 0.35rem;
  }

  .hour-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 0.8rem;
  }

  .hour-name {
    font-weight: 700;
  }

  .hour-clock {
    color: var(--muted);
  }

  .hour-mid {
    display: flex;
    align-items: center;
    gap: 0.55rem;
  }

  .hour-temp {
    font-size: 1.35rem;
  }

  .hour-cond {
    font-size: 0.84rem;
    font-weight: 600;
  }

  .hour-foot {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem 0.6rem;
    font-size: 0.76rem;
    color: var(--muted);
  }

  .hour-foot span {
    display: inline-flex;
    align-items: center;
    gap: 0.2rem;
  }

  .wt-outfit-wrap {
    margin-block-start: 0.9rem;
    display: grid;
    gap: 0.55rem;
  }

  .wt-local-summary {
    margin: 0;
    padding: 0.52rem 0.75rem;
    border-radius: 10px;
    background: var(--accent-soft);
    color: var(--text);
    font-size: 0.86rem;
    font-weight: 600;
  }

  .hint-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-block-start: 0.9rem;
  }

  .hint-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    padding: 0.38rem 0.72rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-alt);
    font-size: 0.84rem;
    font-weight: 600;
  }

  .hint-pill.tone-cold {
    background: var(--accent-soft);
    border-color: color-mix(in srgb, var(--accent) 45%, var(--border));
  }

  .hint-pill.tone-rain {
    background: color-mix(in srgb, #dbeafe 55%, var(--surface));
  }

  .hint-pill.tone-warm {
    background: var(--warn-soft);
  }

  @media (prefers-reduced-motion: no-preference) {
    .hour-card {
      transition: transform 0.16s ease, border-color 0.16s ease;
    }

    .hour-card:hover {
      transform: translateY(-2px);
    }
  }
</style>
