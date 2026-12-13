<script lang="ts">
  import type { KidOutfitPlan } from "../lib/outfit";

  interface Props {
    plan: KidOutfitPlan;
  }

  let { plan }: Props = $props();

  const hasAcc = (id: KidOutfitPlan["accessories"][number]): boolean =>
    plan.accessories.includes(id);

  const mascotLabel = $derived(
    `Plyšový méďa oblečený podle počasí: ${plan.tiles.map((t) => t.label).join(", ")}`,
  );
</script>

<svg
  class="plushie-svg mood-{plan.mood}"
  viewBox="0 0 220 240"
  preserveAspectRatio="xMidYMid meet"
  role="img"
  aria-label={mascotLabel}
>
  <!-- 1. Weather backdrop disc -->
  <circle cx="110" cy="124" r="94" class="backdrop-disc" />

  {#if plan.mood === "snow"}
    <path d="M26 196 Q110 180 194 196 A94 94 0 0 1 26 196 Z" fill="#eff6ff" opacity="0.9" />
    <g class="anim-snow" stroke="#bae6fd" stroke-width="2" stroke-linecap="round">
      <g transform="translate(42 64)">
        <line x1="-5" y1="0" x2="5" y2="0" />
        <line x1="0" y1="-5" x2="0" y2="5" />
        <line x1="-3.5" y1="-3.5" x2="3.5" y2="3.5" />
        <line x1="-3.5" y1="3.5" x2="3.5" y2="-3.5" />
      </g>
      <g transform="translate(176 74)">
        <line x1="-4.5" y1="0" x2="4.5" y2="0" />
        <line x1="0" y1="-4.5" x2="0" y2="4.5" />
        <line x1="-3" y1="-3" x2="3" y2="3" />
        <line x1="-3" y1="3" x2="3" y2="-3" />
      </g>
      <circle cx="54" cy="112" r="3" fill="#e0f2fe" stroke="none" />
      <circle cx="168" cy="126" r="2.6" fill="#e0f2fe" stroke="none" />
      <circle cx="38" cy="150" r="2.2" fill="#e0f2fe" stroke="none" />
    </g>
  {:else if plan.mood === "rain" || plan.mood === "storm"}
    <ellipse cx="110" cy="206" rx="64" ry="10" fill="#bae6fd" opacity="0.65" />
    <g class="anim-rain" stroke="#0ea5e9" stroke-width="2.4" stroke-linecap="round">
      <line x1="42" y1="74" x2="36" y2="90" />
      <line x1="56" y1="104" x2="50" y2="120" />
      <line x1="172" y1="68" x2="166" y2="84" />
      <line x1="180" y1="112" x2="174" y2="128" />
      <line x1="46" y1="146" x2="40" y2="162" />
    </g>
    {#if plan.mood === "storm"}
      <polygon
        points="166,44 156,63 165,63 160,78 175,58 166,58"
        fill="#facc15"
        stroke="#ca8a04"
        stroke-width="1.2"
        stroke-linejoin="round"
      />
    {/if}
  {:else if plan.mood === "sun"}
    <g class="anim-sun">
      <circle cx="46" cy="56" r="16" fill="#fbbf24" />
      <circle cx="46" cy="56" r="22" fill="#fde68a" opacity="0.4" />
      <g stroke="#f59e0b" stroke-width="2.4" stroke-linecap="round">
        <line x1="46" y1="30" x2="46" y2="35" />
        <line x1="46" y1="77" x2="46" y2="82" />
        <line x1="20" y1="56" x2="25" y2="56" />
        <line x1="67" y1="56" x2="72" y2="56" />
        <line x1="28" y1="38" x2="32" y2="42" />
        <line x1="60" y1="70" x2="64" y2="74" />
      </g>
    </g>
  {:else if plan.mood === "wind"}
    <g class="anim-wind" fill="none" stroke="#38bdf8" stroke-width="2.6" stroke-linecap="round" opacity="0.72">
      <path d="M26 76 H66 A9 9 0 1 0 58 67" />
      <path d="M150 96 H184 A8 8 0 1 1 176 104" />
      <path d="M30 144 H58" />
    </g>
  {:else}
    <g fill="#f1f5f9" stroke="#cbd5e1" stroke-width="1.5">
      <circle cx="44" cy="64" r="11" />
      <circle cx="58" cy="58" r="14" />
      <circle cx="71" cy="65" r="10" />
      <rect x="34" y="64" width="46" height="12" rx="6" stroke="none" />
    </g>
  {/if}

  <!-- Ground shadow under feet -->
  <ellipse cx="110" cy="204" rx="44" ry="7" fill="#0f172a" opacity="0.1" />

  <!-- 2. Umbrella behind head/body if carried -->
  {#if hasAcc("umbrella")}
    <g>
      <line x1="48" y1="42" x2="48" y2="150" stroke="#7a4b26" stroke-width="3.2" stroke-linecap="round" />
      <path d="M48 150 v6 a6 6 0 0 0 12 0" fill="none" stroke="#b45309" stroke-width="3.2" stroke-linecap="round" />
      <path
        d="M12 66 Q48 24 84 66 Q72 60 60 66 Q48 60 36 66 Q24 60 12 66 Z"
        fill="#ef4444"
        stroke="#991b1b"
        stroke-width="2"
        stroke-linejoin="round"
      />
      <circle cx="34" cy="54" r="3.2" fill="#fef2f2" />
      <circle cx="50" cy="46" r="3.2" fill="#fef2f2" />
      <circle cx="64" cy="55" r="3.2" fill="#fef2f2" />
    </g>
  {/if}

  <!-- 3. Bear ears (behind head) -->
  <g stroke="#7a4b26" stroke-width="2.4">
    <circle cx="74" cy="46" r="16" fill="#c98a55" />
    <circle cx="74" cy="46" r="9" fill="#f3d4b0" stroke="none" />
    <circle cx="146" cy="46" r="16" fill="#c98a55" />
    <circle cx="146" cy="46" r="9" fill="#f3d4b0" stroke="none" />
  </g>

  <!-- 4. Legs & Bottoms -->
  {#if plan.bottom === "snow-pants"}
    <g stroke="#1e3a5f" stroke-width="2.2" stroke-linejoin="round">
      <rect x="78" y="148" width="26" height="44" rx="10" fill="#1e5a7d" />
      <rect x="116" y="148" width="26" height="44" rx="10" fill="#1e5a7d" />
      <rect x="82" y="164" width="18" height="12" rx="4" fill="#2c759e" stroke="none" />
      <rect x="120" y="164" width="18" height="12" rx="4" fill="#2c759e" stroke="none" />
    </g>
  {:else if plan.bottom === "shorts"}
    <g>
      <rect x="82" y="166" width="18" height="24" rx="8" fill="#c98a55" stroke="#7a4b26" stroke-width="2.2" />
      <rect x="120" y="166" width="18" height="24" rx="8" fill="#c98a55" stroke="#7a4b26" stroke-width="2.2" />
      <rect x="77" y="146" width="28" height="26" rx="9" fill="#0d9488" stroke="#115e59" stroke-width="2.2" />
      <rect x="115" y="146" width="28" height="26" rx="9" fill="#0d9488" stroke="#115e59" stroke-width="2.2" />
    </g>
  {:else}
    <g stroke="#1e3a8a" stroke-width="2.2" stroke-linejoin="round">
      <rect x="79" y="148" width="24" height="44" rx="9" fill="#3b6cb7" />
      <rect x="117" y="148" width="24" height="44" rx="9" fill="#3b6cb7" />
      <line x1="91" y1="154" x2="91" y2="188" stroke="#60a5fa" stroke-width="1.4" stroke-dasharray="3 3" />
      <line x1="129" y1="154" x2="129" y2="188" stroke="#60a5fa" stroke-width="1.4" stroke-dasharray="3 3" />
    </g>
  {/if}

  <!-- 5. Footwear -->
  {#if plan.footwear === "winter-boots"}
    <g stroke="#5b2323" stroke-width="2.2" stroke-linejoin="round">
      <path d="M72 184 h32 v16 a6 6 0 0 1 -6 6 H74 a6 6 0 0 1 -6 -6 v-10 a6 6 0 0 1 4 -6 Z" fill="#9a3412" />
      <path d="M116 184 h32 a6 6 0 0 1 4 6 v10 a6 6 0 0 1 -6 6 h-24 a6 6 0 0 1 -6 -6 v-16 Z" fill="#9a3412" />
      <rect x="74" y="182" width="28" height="7" rx="3.5" fill="#fef3c7" stroke="#92400e" stroke-width="1.4" />
      <rect x="118" y="182" width="28" height="7" rx="3.5" fill="#fef3c7" stroke="#92400e" stroke-width="1.4" />
    </g>
  {:else if plan.footwear === "rain-boots"}
    <g stroke="#a16207" stroke-width="2.2" stroke-linejoin="round">
      <path d="M74 176 h28 v24 a5 5 0 0 1 -5 5 H72 a5 5 0 0 1 -5 -5 v-5 a5 5 0 0 1 7 -4 v-15 Z" fill="#facc15" />
      <path d="M118 176 h28 v15 a5 5 0 0 1 7 4 v5 a5 5 0 0 1 -5 5 h-25 a5 5 0 0 1 -5 -5 v-24 Z" fill="#facc15" />
      <line x1="82" y1="181" x2="82" y2="195" stroke="#fef9c3" stroke-width="2.4" stroke-linecap="round" />
      <line x1="126" y1="181" x2="126" y2="195" stroke="#fef9c3" stroke-width="2.4" stroke-linecap="round" />
    </g>
  {:else}
    <g stroke="#7f1d1d" stroke-width="2" stroke-linejoin="round">
      <path d="M70 190 q0 -8 10 -8 h22 v16 h-28 a4 4 0 0 1 -4 -4 Z" fill="#ef4444" />
      <path d="M118 182 h22 q10 0 10 8 v4 a4 4 0 0 1 -4 4 h-28 Z" fill="#ef4444" />
      <rect x="70" y="196" width="32" height="5" rx="2.5" fill="#ffffff" />
      <rect x="118" y="196" width="32" height="5" rx="2.5" fill="#ffffff" />
    </g>
  {/if}

  <!-- 6. Arms & Top Layer -->
  {#if plan.top === "tshirt" && !hasAcc("raincoat")}
    <!-- Short-sleeve bear arms -->
    <g stroke="#7a4b26" stroke-width="2.2">
      <path d="M72 114 Q52 126 52 146" fill="none" stroke="#c98a55" stroke-width="17" stroke-linecap="round" />
      <path d="M148 114 Q168 126 168 146" fill="none" stroke="#c98a55" stroke-width="17" stroke-linecap="round" />
    </g>
    <!-- T-shirt sleeves + torso -->
    <g stroke="#115e59" stroke-width="2.2" stroke-linejoin="round">
      <path d="M76 106 L58 120 L66 132 L78 122 Z" fill="#14b8a6" />
      <path d="M144 106 L162 120 L154 132 L142 122 Z" fill="#14b8a6" />
      <rect x="74" y="102" width="72" height="54" rx="18" fill="#14b8a6" />
      <rect x="75" y="122" width="70" height="9" fill="#fef3c7" stroke="none" />
      <rect x="75" y="138" width="70" height="8" fill="#fef3c7" stroke="none" />
    </g>
  {:else}
    <!-- Sleeves for coat / jacket / hoodie -->
    {@const sleeveColor = hasAcc("raincoat")
      ? "#facc15"
      : plan.top === "arctic-coat"
        ? "#e11d48"
        : plan.top === "winter-coat"
          ? "#0f766e"
          : plan.top === "spring-jacket"
            ? "#d97706"
            : "#0284c7"}
    {@const sleeveStroke = hasAcc("raincoat")
      ? "#a16207"
      : plan.top === "arctic-coat"
        ? "#881337"
        : plan.top === "winter-coat"
          ? "#134e4a"
          : plan.top === "spring-jacket"
            ? "#78350f"
            : "#075985"}

    <g stroke-linecap="round">
      <path d="M74 114 Q52 126 52 146" fill="none" stroke={sleeveStroke} stroke-width="22" />
      <path d="M74 114 Q52 126 52 146" fill="none" stroke={sleeveColor} stroke-width="17.5" />
      <path d="M146 114 Q168 126 168 146" fill="none" stroke={sleeveStroke} stroke-width="22" />
      <path d="M146 114 Q168 126 168 146" fill="none" stroke={sleeveColor} stroke-width="17.5" />
    </g>

    {#if hasAcc("raincoat")}
      <g stroke="#a16207" stroke-width="2.2" stroke-linejoin="round">
        <path d="M76 102 Q110 96 144 102 L152 158 Q110 165 68 158 Z" fill="#facc15" />
        <line x1="110" y1="104" x2="110" y2="160" stroke="#ca8a04" stroke-width="2" />
        <circle cx="105" cy="118" r="2.2" fill="#854d0e" stroke="none" />
        <circle cx="105" cy="134" r="2.2" fill="#854d0e" stroke="none" />
        <circle cx="105" cy="150" r="2.2" fill="#854d0e" stroke="none" />
        <rect x="79" y="136" width="16" height="12" rx="3" fill="#fde047" />
        <rect x="125" y="136" width="16" height="12" rx="3" fill="#fde047" />
      </g>
    {:else if plan.top === "arctic-coat"}
      <g stroke="#881337" stroke-width="2.2" stroke-linejoin="round">
        <rect x="71" y="102" width="78" height="58" rx="20" fill="#e11d48" />
        <!-- Fluffy collar trim -->
        <ellipse cx="110" cy="106" rx="30" ry="9" fill="#fef3c7" stroke="#b45309" stroke-width="1.6" />
        <!-- Quilted ribs -->
        <line x1="74" y1="126" x2="146" y2="126" stroke="#be123c" stroke-width="1.8" />
        <line x1="74" y1="142" x2="146" y2="142" stroke="#be123c" stroke-width="1.8" />
        <line x1="110" y1="110" x2="110" y2="159" stroke="#fda4af" stroke-width="2.2" />
      </g>
    {:else if plan.top === "winter-coat"}
      <g stroke="#134e4a" stroke-width="2.2" stroke-linejoin="round">
        <rect x="72" y="102" width="76" height="56" rx="19" fill="#0f766e" />
        <line x1="75" y1="125" x2="145" y2="125" stroke="#115e59" stroke-width="1.8" />
        <line x1="75" y1="142" x2="145" y2="142" stroke="#115e59" stroke-width="1.8" />
        <line x1="110" y1="104" x2="110" y2="157" stroke="#5eead4" stroke-width="2" />
        <circle cx="104" cy="118" r="2.3" fill="#fef3c7" stroke="none" />
        <circle cx="104" cy="134" r="2.3" fill="#fef3c7" stroke="none" />
        <circle cx="104" cy="149" r="2.3" fill="#fef3c7" stroke="none" />
      </g>
    {:else if plan.top === "spring-jacket"}
      <g stroke="#78350f" stroke-width="2.2" stroke-linejoin="round">
        <rect x="73" y="102" width="74" height="54" rx="18" fill="#d97706" />
        <path d="M88 102 L110 116 L132 102 Z" fill="#fef3c7" />
        <line x1="110" y1="114" x2="110" y2="155" stroke="#fef3c7" stroke-width="2.2" />
        <rect x="81" y="132" width="16" height="12" rx="4" fill="#f59e0b" />
        <rect x="123" y="132" width="16" height="12" rx="4" fill="#f59e0b" />
      </g>
    {:else}
      <!-- Hoodie -->
      <g stroke="#075985" stroke-width="2.2" stroke-linejoin="round">
        <rect x="73" y="102" width="74" height="54" rx="18" fill="#0284c7" />
        <path d="M87 134 h46 l4 15 h-54 Z" fill="#38bdf8" />
        <line x1="102" y1="108" x2="102" y2="126" stroke="#e0f2fe" stroke-width="2.2" stroke-linecap="round" />
        <line x1="118" y1="108" x2="118" y2="126" stroke="#e0f2fe" stroke-width="2.2" stroke-linecap="round" />
      </g>
    {/if}
  {/if}

  <!-- 7. Paws / Mittens & Water Bottle -->
  {#if hasAcc("gloves")}
    <g stroke="#881337" stroke-width="2">
      <circle cx="51" cy="148" r="10.5" fill="#f43f5e" />
      <circle cx="58" cy="143" r="4.5" fill="#f43f5e" />
      <circle cx="169" cy="148" r="10.5" fill="#f43f5e" />
      <circle cx="162" cy="143" r="4.5" fill="#f43f5e" />
    </g>
  {:else}
    <g stroke="#7a4b26" stroke-width="2.1">
      <circle cx="51" cy="148" r="9.5" fill="#c98a55" />
      <circle cx="51" cy="148" r="4.5" fill="#f3d4b0" stroke="none" />
      <circle cx="169" cy="148" r="9.5" fill="#c98a55" />
      <circle cx="169" cy="148" r="4.5" fill="#f3d4b0" stroke="none" />
    </g>
  {/if}

  {#if hasAcc("water-bottle")}
    <g transform="translate(174 134)" stroke="#0369a1" stroke-width="1.8" stroke-linejoin="round">
      <rect x="0" y="7" width="16" height="28" rx="5" fill="#38bdf8" />
      <rect x="4" y="1" width="8" height="6" rx="2" fill="#0284c7" />
      <rect x="2" y="15" width="12" height="10" rx="2" fill="#e0f2fe" stroke="none" />
    </g>
  {/if}

  <!-- 8. Scarf -->
  {#if hasAcc("scarf")}
    <g stroke="#991b1b" stroke-width="2" stroke-linejoin="round">
      <rect x="120" y="106" width="15" height="32" rx="6" fill="#ef4444" />
      <rect x="121" y="118" width="13" height="5" fill="#fef3c7" stroke="none" />
      <rect x="121" y="128" width="13" height="4" fill="#fef3c7" stroke="none" />
      <rect x="80" y="96" width="60" height="15" rx="7.5" fill="#ef4444" />
      <rect x="92" y="97.5" width="7" height="12" fill="#fef3c7" stroke="none" />
      <rect x="112" y="97.5" width="7" height="12" fill="#fef3c7" stroke="none" />
    </g>
  {/if}

  <!-- 9. Plushie Bear Head & Face -->
  <g>
    <ellipse cx="110" cy="76" rx="38" ry="33" fill="#c98a55" stroke="#7a4b26" stroke-width="2.4" />
    <!-- Plushie stitch seam -->
    <path d="M110 44 v9" stroke="#7a4b26" stroke-width="1.4" stroke-dasharray="2.5 2.5" opacity="0.55" />
    <!-- Cream snout -->
    <ellipse cx="110" cy="85" rx="17" ry="13" fill="#f6dfc0" />
    <!-- Rosy cheeks -->
    <ellipse cx="83" cy="83" rx="6.5" ry="4" fill="#f29da0" opacity="0.7" />
    <ellipse cx="137" cy="83" rx="6.5" ry="4" fill="#f29da0" opacity="0.7" />
    <!-- Eyes + white catchlights -->
    <circle cx="94" cy="71" r="4.4" fill="#291d14" />
    <circle cx="92.6" cy="69.4" r="1.5" fill="#ffffff" />
    <circle cx="126" cy="71" r="4.4" fill="#291d14" />
    <circle cx="124.6" cy="69.4" r="1.5" fill="#ffffff" />
    <!-- Nose & cheerful smile -->
    <ellipse cx="110" cy="81" rx="5.5" ry="4" fill="#3b2618" />
    <ellipse cx="108.5" cy="79.8" rx="1.8" ry="1" fill="#ffffff" opacity="0.55" />
    <path d="M103 89 Q110 95 117 89" fill="none" stroke="#3b2618" stroke-width="2.2" stroke-linecap="round" />
  </g>

  <!-- 10. Headwear & Eyewear -->
  {#if hasAcc("beanie")}
    <g stroke="#9a3412" stroke-width="2.2" stroke-linejoin="round">
      <circle cx="110" cy="24" r="9" fill="#fef3c7" />
      <path d="M74 58 Q78 27 110 27 Q142 27 146 58 Z" fill="#ea580c" />
      <rect x="71" y="51" width="78" height="12" rx="6" fill="#fb923c" />
      <line x1="87" y1="52" x2="87" y2="62" stroke="#c2410c" stroke-width="1.8" />
      <line x1="102" y1="52" x2="102" y2="62" stroke="#c2410c" stroke-width="1.8" />
      <line x1="118" y1="52" x2="118" y2="62" stroke="#c2410c" stroke-width="1.8" />
      <line x1="133" y1="52" x2="133" y2="62" stroke="#c2410c" stroke-width="1.8" />
    </g>
  {:else if hasAcc("sun-cap")}
    <g stroke="#115e59" stroke-width="2.2" stroke-linejoin="round">
      <path d="M75 58 Q80 32 110 32 Q140 32 145 58 Z" fill="#14b8a6" />
      <path d="M74 56 Q116 49 160 61 Q124 63 74 56 Z" fill="#f59e0b" stroke="#92400e" />
      <circle cx="110" cy="31" r="3" fill="#f59e0b" stroke="#92400e" />
    </g>
  {/if}

  {#if hasAcc("sunglasses")}
    <g>
      <rect x="82" y="64" width="23" height="15" rx="6" fill="#1e293b" stroke="#0f172a" stroke-width="2" />
      <rect x="115" y="64" width="23" height="15" rx="6" fill="#1e293b" stroke="#0f172a" stroke-width="2" />
      <line x1="105" y1="70" x2="115" y2="70" stroke="#0f172a" stroke-width="2.4" />
      <line x1="87" y1="68" x2="93" y2="74" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" />
      <line x1="120" y1="68" x2="126" y2="74" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" />
    </g>
  {/if}
</svg>

<style>
  .plushie-svg {
    display: block;
    inline-size: clamp(134px, 28%, 168px);
    aspect-ratio: 220 / 240;
    flex-shrink: 0;
  }

  .backdrop-disc {
    fill: color-mix(in oklab, var(--accent-soft) 72%, var(--surface));
    stroke: color-mix(in oklab, var(--accent) 20%, var(--border));
    stroke-width: 1.5;
  }

  .plushie-svg.mood-snow .backdrop-disc {
    fill: color-mix(in oklab, #dbeafe 68%, var(--surface));
  }

  .plushie-svg.mood-rain .backdrop-disc,
  .plushie-svg.mood-storm .backdrop-disc {
    fill: color-mix(in oklab, #e0f2fe 68%, var(--surface));
  }

  .plushie-svg.mood-sun .backdrop-disc {
    fill: color-mix(in oklab, #fef3c7 75%, var(--surface));
  }

  @media (prefers-color-scheme: dark) {
    :global(:root:not([data-theme="light"])) .plushie-svg.mood-snow .backdrop-disc,
    :global(:root:not([data-theme="light"])) .plushie-svg.mood-rain .backdrop-disc,
    :global(:root:not([data-theme="light"])) .plushie-svg.mood-storm .backdrop-disc {
      fill: color-mix(in oklab, var(--ic-rain) 18%, var(--surface-alt));
    }

    :global(:root:not([data-theme="light"])) .plushie-svg.mood-sun .backdrop-disc {
      fill: color-mix(in oklab, var(--honey) 18%, var(--surface-alt));
    }
  }

  :global(:root[data-theme="dark"]) .plushie-svg.mood-snow .backdrop-disc,
  :global(:root[data-theme="dark"]) .plushie-svg.mood-rain .backdrop-disc,
  :global(:root[data-theme="dark"]) .plushie-svg.mood-storm .backdrop-disc {
    fill: color-mix(in oklab, var(--ic-rain) 18%, var(--surface-alt));
  }

  :global(:root[data-theme="dark"]) .plushie-svg.mood-sun .backdrop-disc {
    fill: color-mix(in oklab, var(--honey) 18%, var(--surface-alt));
  }

  @media (prefers-reduced-motion: no-preference) {
    .anim-snow {
      animation: plushie-float 3.4s ease-in-out infinite alternate;
    }

    .anim-rain {
      animation: plushie-rain 1.4s ease-in-out infinite alternate;
    }

    .anim-sun {
      transform-origin: 46px 56px;
      animation: plushie-pulse 4s ease-in-out infinite alternate;
    }

    .anim-wind {
      animation: plushie-sway 2.8s ease-in-out infinite alternate;
    }

    @keyframes plushie-float {
      from { transform: translateY(-2px); }
      to { transform: translateY(4px); }
    }

    @keyframes plushie-rain {
      from { transform: translate(1px, -2px); }
      to { transform: translate(-2px, 3px); }
    }

    @keyframes plushie-pulse {
      from { transform: scale(0.96); }
      to { transform: scale(1.04); }
    }

    @keyframes plushie-sway {
      from { transform: translateX(-2px); }
      to { transform: translateX(3px); }
    }
  }
</style>
