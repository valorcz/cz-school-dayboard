<script lang="ts">
  import type { KidOutfitPlan, OutfitItemId } from "../lib/outfit";
  import PlushieMascot from "./PlushieMascot.svelte";

  interface Props {
    plan: KidOutfitPlan;
    dayKey: string;
  }

  let { plan, dayKey }: Props = $props();

  let checkedIds = $state<OutfitItemId[]>([]);

  $effect(() => {
    void dayKey;
    checkedIds = [];
  });

  function toggleTile(id: OutfitItemId): void {
    if (checkedIds.includes(id)) {
      checkedIds = checkedIds.filter((x) => x !== id);
    } else {
      checkedIds = [...checkedIds, id];
    }
  }

  const totalCount = $derived(plan.tiles.length);
  const doneCount = $derived(
    plan.tiles.filter((tile) => checkedIds.includes(tile.id)).length,
  );
  const allDone = $derived(totalCount > 0 && doneCount === totalCount);
</script>

<div class="outfit-panel">
  <div class="outfit-head">
    <div class="outfit-title-wrap">
      <strong class="outfit-heading">Méďa radí, co na sebe</strong>
      {#if doneCount > 0}
        <span class="badge {allDone ? 'badge-ok' : 'badge-accent'}">
          {allDone ? "Vše připraveno!" : `${doneCount} / ${totalCount} připraveno`}
        </span>
      {/if}
    </div>
    {#if doneCount > 0}
      <button
        type="button"
        class="outfit-reset-btn"
        onclick={() => (checkedIds = [])}
      >
        Znovu
      </button>
    {/if}
  </div>

  {#if plan.layeringNote}
    <div class="outfit-layer-note">{plan.layeringNote}</div>
  {/if}

  <div class="outfit-body">
    <div class="outfit-mascot-col">
      <PlushieMascot {plan} />
    </div>

    <div class="outfit-tiles" role="group" aria-label="Seznam oblečení pro děti">
      {#each plan.tiles as tile (tile.id)}
        {@const isChecked = checkedIds.includes(tile.id)}
        <button
          type="button"
          class="outfit-tile tone-{tile.tone} {isChecked ? 'is-checked' : ''}"
          aria-pressed={isChecked}
          onclick={() => toggleTile(tile.id)}
        >
          {#if isChecked}
            <span class="tile-check" aria-hidden="true">✓</span>
          {/if}
          <svg
            class="tile-svg"
            viewBox="0 0 48 48"
            preserveAspectRatio="xMidYMid meet"
            aria-hidden="true"
          >
            {#if tile.id === "arctic-coat"}
              <g stroke="#881337" stroke-width="2" stroke-linejoin="round">
                <path d="M16 10 L8 20 L12 24 L16 20 V39 H32 V20 L36 24 L40 20 L32 10 Z" fill="#e11d48" />
                <ellipse cx="24" cy="11" rx="8" ry="3.5" fill="#fef3c7" stroke="#b45309" stroke-width="1.5" />
                <line x1="17" y1="24" x2="31" y2="24" stroke="#be123c" stroke-width="1.5" />
                <line x1="17" y1="31" x2="31" y2="31" stroke="#be123c" stroke-width="1.5" />
                <line x1="24" y1="14" x2="24" y2="39" stroke="#fda4af" stroke-width="1.8" />
              </g>
            {:else if tile.id === "winter-coat"}
              <g stroke="#134e4a" stroke-width="2" stroke-linejoin="round">
                <path d="M16 10 L8 20 L12 24 L16 20 V39 H32 V20 L36 24 L40 20 L32 10 L24 14 Z" fill="#0f766e" />
                <line x1="17" y1="24" x2="31" y2="24" stroke="#115e59" stroke-width="1.5" />
                <line x1="17" y1="31" x2="31" y2="31" stroke="#115e59" stroke-width="1.5" />
                <line x1="24" y1="14" x2="24" y2="39" stroke="#5eead4" stroke-width="1.8" />
              </g>
            {:else if tile.id === "spring-jacket"}
              <g stroke="#78350f" stroke-width="2" stroke-linejoin="round">
                <path d="M16 11 L8 20 L12 24 L16 20 V38 H32 V20 L36 24 L40 20 L32 11 Z" fill="#d97706" />
                <path d="M18 11 L24 17 L30 11 Z" fill="#fef3c7" />
                <line x1="24" y1="17" x2="24" y2="38" stroke="#fef3c7" stroke-width="1.8" />
              </g>
            {:else if tile.id === "hoodie"}
              <g stroke="#075985" stroke-width="2" stroke-linejoin="round">
                <path d="M16 12 Q24 6 32 12 L40 21 L35 25 L32 21 V38 H16 V21 L13 25 L8 21 Z" fill="#0284c7" />
                <path d="M18 28 H30 L32 35 H16 Z" fill="#38bdf8" />
                <line x1="22" y1="14" x2="22" y2="22" stroke="#e0f2fe" stroke-width="1.8" stroke-linecap="round" />
                <line x1="26" y1="14" x2="26" y2="22" stroke="#e0f2fe" stroke-width="1.8" stroke-linecap="round" />
              </g>
            {:else if tile.id === "tshirt"}
              <g stroke="#115e59" stroke-width="2" stroke-linejoin="round">
                <path d="M16 11 Q24 16 32 11 L40 18 L35 24 L32 21 V38 H16 V21 L13 24 L8 18 Z" fill="#14b8a6" />
                <rect x="17" y="23" width="14" height="4" fill="#fef3c7" stroke="none" />
                <rect x="17" y="30" width="14" height="4" fill="#fef3c7" stroke="none" />
              </g>
            {:else if tile.id === "snow-pants"}
              <g stroke="#1e3a5f" stroke-width="2" stroke-linejoin="round">
                <path d="M15 9 H33 L35 40 H26 L24 23 L22 40 H13 Z" fill="#1e5a7d" />
                <rect x="15" y="26" width="6" height="5" rx="1.5" fill="#38bdf8" stroke="none" />
                <rect x="27" y="26" width="6" height="5" rx="1.5" fill="#38bdf8" stroke="none" />
              </g>
            {:else if tile.id === "pants"}
              <g stroke="#1e3a8a" stroke-width="2" stroke-linejoin="round">
                <path d="M15 9 H33 L35 40 H26 L24 22 L22 40 H13 Z" fill="#3b6cb7" />
                <line x1="15" y1="14" x2="33" y2="14" stroke="#93c5fd" stroke-width="1.5" />
              </g>
            {:else if tile.id === "shorts"}
              <g stroke="#115e59" stroke-width="2" stroke-linejoin="round">
                <path d="M13 13 H35 L37 33 H26 L24 24 L22 33 H11 Z" fill="#0d9488" />
                <line x1="13" y1="18" x2="35" y2="18" stroke="#5eead4" stroke-width="1.5" />
              </g>
            {:else if tile.id === "winter-boots"}
              <g stroke="#5b2323" stroke-width="2" stroke-linejoin="round">
                <path d="M15 14 H28 V28 H35 A4 4 0 0 1 39 32 V37 H13 V14 Z" fill="#9a3412" />
                <rect x="13" y="12" width="17" height="5" rx="2.5" fill="#fef3c7" stroke="#92400e" stroke-width="1.4" />
                <rect x="13" y="36" width="26" height="4" rx="2" fill="#451a03" />
              </g>
            {:else if tile.id === "rain-boots"}
              <g stroke="#a16207" stroke-width="2" stroke-linejoin="round">
                <path d="M15 11 H28 V28 H35 A4 4 0 0 1 39 32 V37 H13 V11 Z" fill="#facc15" />
                <line x1="19" y1="16" x2="19" y2="29" stroke="#fef9c3" stroke-width="2.2" stroke-linecap="round" />
                <rect x="13" y="36" width="26" height="4" rx="2" fill="#854d0e" />
              </g>
            {:else if tile.id === "sneakers"}
              <g stroke="#7f1d1d" stroke-width="2" stroke-linejoin="round">
                <path d="M10 28 L16 19 L25 23 L36 26 A4 4 0 0 1 39 30 V34 H10 Z" fill="#ef4444" />
                <rect x="10" y="33" width="29" height="4.5" rx="2" fill="#ffffff" />
                <line x1="22" y1="21" x2="25" y2="25" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" />
              </g>
            {:else if tile.id === "beanie"}
              <g stroke="#9a3412" stroke-width="2" stroke-linejoin="round">
                <circle cx="24" cy="11" r="4.5" fill="#fef3c7" />
                <path d="M11 32 Q12 14 24 14 Q36 14 37 32 Z" fill="#ea580c" />
                <rect x="9" y="29" width="30" height="8" rx="4" fill="#fb923c" />
                <line x1="17" y1="30" x2="17" y2="36" stroke="#c2410c" stroke-width="1.6" />
                <line x1="24" y1="30" x2="24" y2="36" stroke="#c2410c" stroke-width="1.6" />
                <line x1="31" y1="30" x2="31" y2="36" stroke="#c2410c" stroke-width="1.6" />
              </g>
            {:else if tile.id === "scarf"}
              <g stroke="#991b1b" stroke-width="2" stroke-linejoin="round">
                <rect x="26" y="18" width="10" height="21" rx="4" fill="#ef4444" />
                <rect x="26.5" y="25" width="9" height="3.5" fill="#fef3c7" stroke="none" />
                <rect x="26.5" y="32" width="9" height="3.5" fill="#fef3c7" stroke="none" />
                <rect x="10" y="12" width="28" height="10" rx="5" fill="#ef4444" />
                <rect x="16" y="13" width="4.5" height="8" fill="#fef3c7" stroke="none" />
              </g>
            {:else if tile.id === "gloves"}
              <g stroke="#881337" stroke-width="2" stroke-linejoin="round">
                <path d="M12 22 a8 8 0 0 1 16 0 v9 H12 Z" fill="#f43f5e" />
                <circle cx="29" cy="24" r="4.2" fill="#f43f5e" />
                <rect x="11" y="30" width="18" height="5" rx="2.5" fill="#fda4af" />
              </g>
            {:else if tile.id === "umbrella"}
              <g>
                <line x1="24" y1="10" x2="24" y2="35" stroke="#7a4b26" stroke-width="2.6" stroke-linecap="round" />
                <path d="M24 35 v2 a3.5 3.5 0 0 0 7 0" fill="none" stroke="#b45309" stroke-width="2.6" stroke-linecap="round" />
                <path d="M7 24 Q24 6 41 24 Q35 21 30 24 Q24 21 18 24 Q13 21 7 24 Z" fill="#ef4444" stroke="#991b1b" stroke-width="2" stroke-linejoin="round" />
                <circle cx="17" cy="18" r="2" fill="#fef2f2" />
                <circle cx="26" cy="14" r="2" fill="#fef2f2" />
                <circle cx="32" cy="19" r="2" fill="#fef2f2" />
              </g>
            {:else if tile.id === "raincoat"}
              <g stroke="#a16207" stroke-width="2" stroke-linejoin="round">
                <path d="M17 11 Q24 5 31 11 L39 20 L35 24 L32 21 L35 39 H13 L16 21 L13 24 L9 20 Z" fill="#facc15" />
                <line x1="24" y1="13" x2="24" y2="39" stroke="#ca8a04" stroke-width="1.8" />
                <circle cx="22" cy="21" r="1.4" fill="#854d0e" stroke="none" />
                <circle cx="22" cy="28" r="1.4" fill="#854d0e" stroke="none" />
              </g>
            {:else if tile.id === "sun-cap"}
              <g stroke="#115e59" stroke-width="2" stroke-linejoin="round">
                <path d="M10 30 Q12 13 24 13 Q36 13 38 30 Z" fill="#14b8a6" />
                <path d="M10 29 Q27 25 43 32 Q28 34 10 29 Z" fill="#f59e0b" stroke="#92400e" />
              </g>
            {:else if tile.id === "sunglasses"}
              <g>
                <rect x="7" y="18" width="14" height="11" rx="4.5" fill="#1e293b" stroke="#0f172a" stroke-width="2" />
                <rect x="27" y="18" width="14" height="11" rx="4.5" fill="#1e293b" stroke="#0f172a" stroke-width="2" />
                <line x1="21" y1="22" x2="27" y2="22" stroke="#0f172a" stroke-width="2.4" />
                <line x1="10" y1="21" x2="14" y2="25" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round" />
                <line x1="30" y1="21" x2="34" y2="25" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round" />
              </g>
            {:else}
              <!-- water-bottle -->
              <g stroke="#0369a1" stroke-width="2" stroke-linejoin="round">
                <rect x="19" y="7" width="10" height="5" rx="2" fill="#0284c7" />
                <rect x="15" y="12" width="18" height="27" rx="5" fill="#38bdf8" />
                <rect x="17" y="19" width="14" height="10" rx="2" fill="#e0f2fe" stroke="none" />
              </g>
            {/if}
          </svg>
          <span class="tile-label">{tile.label}</span>
          {#if tile.sublabel}
            <span class="tile-sub">{tile.sublabel}</span>
          {/if}
        </button>
      {/each}
    </div>
  </div>
</div>

<style>
  .outfit-panel {
    container: outfit-box / inline-size;
    padding: 0.72rem 0.78rem;
    border-radius: 14px;
    border: 1px solid var(--border);
    background: color-mix(in oklab, var(--surface-alt) 32%, var(--surface));
    display: grid;
    gap: 0.58rem;
  }

  .outfit-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem;
  }

  .outfit-title-wrap {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .outfit-heading {
    font-family: var(--font-display);
    font-size: 0.96rem;
    font-weight: 600;
  }

  .outfit-reset-btn {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    font: inherit;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.14rem 0.48rem;
    border-radius: 999px;
    cursor: pointer;
  }

  .outfit-reset-btn:hover,
  .outfit-reset-btn:focus-visible {
    border-color: var(--accent);
    color: var(--accent);
  }

  .outfit-layer-note {
    padding: 0.3rem 0.6rem;
    border-radius: 9px;
    background: var(--honey-soft);
    border: 1px solid color-mix(in oklab, var(--honey) 38%, var(--border));
    color: var(--text);
    font-size: 0.78rem;
    font-weight: 600;
  }

  .outfit-body {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 0.75rem;
    align-items: center;
  }

  .outfit-mascot-col {
    display: flex;
    justify-content: center;
  }

  .outfit-tiles {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
    gap: 0.44rem;
  }

  .outfit-tile {
    position: relative;
    padding: 0.48rem 0.36rem 0.44rem;
    border-radius: 12px;
    border: 1.5px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font: inherit;
    display: grid;
    justify-items: center;
    gap: 0.16rem;
    text-align: center;
    cursor: pointer;
    min-inline-size: 0;
  }

  .outfit-tile.tone-cold {
    border-color: color-mix(in oklab, var(--accent) 34%, var(--border));
    background: color-mix(in oklab, var(--accent-soft) 45%, var(--surface));
  }

  .outfit-tile.tone-rain {
    border-color: color-mix(in oklab, var(--ic-rain) 42%, var(--border));
    background: color-mix(in oklab, var(--ic-rain) 10%, var(--surface));
  }

  .outfit-tile.tone-warm {
    border-color: color-mix(in oklab, var(--honey) 42%, var(--border));
    background: color-mix(in oklab, var(--honey-soft) 52%, var(--surface));
  }

  .outfit-tile.tone-mild {
    border-color: var(--border);
    background: color-mix(in oklab, var(--surface-alt) 45%, var(--surface));
  }

  .outfit-tile.is-checked {
    border-color: var(--ok);
    background: color-mix(in oklab, var(--ok-soft) 68%, var(--surface));
  }

  .outfit-tile:hover,
  .outfit-tile:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .tile-check {
    position: absolute;
    inset-block-start: 0.25rem;
    inset-inline-end: 0.28rem;
    inline-size: 1.1rem;
    block-size: 1.1rem;
    border-radius: 999px;
    background: var(--ok);
    color: #ffffff;
    font-size: 0.68rem;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .tile-svg {
    inline-size: 2.35rem;
    block-size: 2.35rem;
    flex-shrink: 0;
  }

  .tile-label {
    font-size: 0.76rem;
    font-weight: 700;
    line-height: 1.18;
  }

  .tile-sub {
    font-size: 0.66rem;
    color: var(--muted);
    line-height: 1.15;
  }

  @container outfit-box (inline-size < 430px) {
    .outfit-body {
      grid-template-columns: 1fr;
    }

    .outfit-tiles {
      grid-template-columns: repeat(auto-fill, minmax(84px, 1fr));
    }
  }
</style>
