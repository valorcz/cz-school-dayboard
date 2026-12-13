import type { WeatherDaily, WeatherHourSlot } from "./types";

export type TopLayerId = "arctic-coat" | "winter-coat" | "spring-jacket" | "hoodie" | "tshirt";
export type BottomLayerId = "snow-pants" | "pants" | "shorts";
export type FootwearId = "winter-boots" | "rain-boots" | "sneakers";
export type AccessoryId =
  | "beanie"
  | "scarf"
  | "gloves"
  | "umbrella"
  | "raincoat"
  | "sun-cap"
  | "sunglasses"
  | "water-bottle";

export type OutfitItemId = TopLayerId | BottomLayerId | FootwearId | AccessoryId;
export type WeatherSceneMood = "snow" | "rain" | "storm" | "wind" | "sun" | "cloudy";
export type AdviceSourceMode = "alojz" | "local" | "both";
export type OutfitTone = "cold" | "mild" | "warm" | "rain" | "wind";

export interface OutfitTile {
  id: OutfitItemId;
  category: "top" | "bottom" | "shoes" | "accessory";
  label: string;
  sublabel?: string;
  tone: OutfitTone;
}

export interface KidOutfitPlan {
  top: TopLayerId;
  afternoonTop: TopLayerId;
  bottom: BottomLayerId;
  footwear: FootwearId;
  accessories: AccessoryId[];
  hasRain: boolean;
  hasSnow: boolean;
  isWindy: boolean;
  isSunnyHot: boolean;
  mood: WeatherSceneMood;
  morningFeels: number | null;
  afternoonFeels: number | null;
  tempMin: number | null;
  tempMax: number | null;
  layeringNote: string | null;
  precipSummary: string;
  localSummary: string;
  tiles: OutfitTile[];
}

const TOP_META: Record<
  TopLayerId,
  { label: string; short: string; accusative: string; locative: string; tone: OutfitTone }
> = {
  "arctic-coat": {
    label: "Teplá péřovka",
    short: "péřovka",
    accusative: "teplou péřovku",
    locative: "teplou péřovku",
    tone: "cold",
  },
  "winter-coat": {
    label: "Zimní bunda",
    short: "zimní bunda",
    accusative: "zimní bundu",
    locative: "zimní bundu",
    tone: "cold",
  },
  "spring-jacket": {
    label: "Přechodová bunda",
    short: "lehká bunda",
    accusative: "přechodovou bundu",
    locative: "přechodovou bundu",
    tone: "mild",
  },
  hoodie: {
    label: "Mikina",
    short: "mikina",
    accusative: "mikinu",
    locative: "mikinu",
    tone: "mild",
  },
  tshirt: {
    label: "Tričko",
    short: "tričko",
    accusative: "tričko",
    locative: "tričko",
    tone: "warm",
  },
};

const BOTTOM_META: Record<BottomLayerId, { label: string; tone: OutfitTone }> = {
  "snow-pants": { label: "Oteplováky", tone: "cold" },
  pants: { label: "Kalhoty", tone: "mild" },
  shorts: { label: "Kraťasy", tone: "warm" },
};

const FOOTWEAR_META: Record<FootwearId, { label: string; tone: OutfitTone }> = {
  "winter-boots": { label: "Zimní boty", tone: "cold" },
  "rain-boots": { label: "Holínky", tone: "rain" },
  sneakers: { label: "Tenisky", tone: "mild" },
};

const ACCESSORY_META: Record<
  AccessoryId,
  { label: string; sublabel?: string; tone: OutfitTone }
> = {
  beanie: { label: "Čepice", tone: "cold" },
  scarf: { label: "Šála", tone: "cold" },
  gloves: { label: "Rukavice", tone: "cold" },
  umbrella: { label: "Deštník", sublabel: "do batohu", tone: "rain" },
  raincoat: { label: "Pláštěnka", sublabel: "proti větru", tone: "rain" },
  "sun-cap": { label: "Kšiltovka", tone: "warm" },
  sunglasses: { label: "Sluneční brýle", tone: "warm" },
  "water-bottle": { label: "Pití navíc", sublabel: "do aktovky", tone: "warm" },
};

function topForFeels(feels: number): TopLayerId {
  if (feels <= -5) return "arctic-coat";
  if (feels <= 5) return "winter-coat";
  if (feels <= 13) return "spring-jacket";
  if (feels <= 20) return "hoodie";
  return "tshirt";
}

function finiteNumbers(values: Array<number | null | undefined>): number[] {
  return values.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
}

function formatTempInt(v: number): number {
  const r = Math.round(v);
  return r === 0 ? 0 : r;
}

function buildPrecipSummary(
  hasPrecip: boolean,
  hasSnow: boolean,
  isStorm: boolean,
  precipHours: number[],
  effMax: number,
): string {
  if (!hasPrecip) {
    return effMax <= 1 ? "Sněžit by nemělo." : "Pršet by nemělo.";
  }
  const noun = isStorm ? "bouřky" : hasSnow ? "sněžení" : "déšť";
  if (precipHours.length === 0) {
    return `Místy během dne ${noun}.`;
  }
  const hasMorning = precipHours.some((h) => h <= 11);
  const hasAfternoon = precipHours.some((h) => h >= 12 && h <= 17);
  const hasEvening = precipHours.some((h) => h >= 18);

  if (hasMorning && !hasAfternoon && !hasEvening) {
    const firstH = Math.min(...precipHours);
    return `Ráno kolem ${firstH}. hodiny ${noun}.`;
  }
  if (!hasMorning && hasAfternoon && !hasEvening) {
    return `Odpoledne ${noun}.`;
  }
  if (!hasMorning && !hasAfternoon && hasEvening) {
    return `Až k večeru ${noun}.`;
  }
  return `Místy během dne ${noun}.`;
}

/**
 * Derive a deterministic kid-friendly clothing plan and Alojz-style Czech advice
 * from Open-Meteo daily and hourly forecast data.
 */
export function deriveKidOutfit(
  day: WeatherDaily | null | undefined,
  hourlySlots: WeatherHourSlot[] = [],
  sensitivityOffset = 0,
): KidOutfitPlan | null {
  if (!day && hourlySlots.length === 0) return null;

  const daytimeSlots = hourlySlots.filter((s) => s.hour >= 7 && s.hour <= 19);
  const morningSlots = daytimeSlots.filter((s) => s.hour >= 7 && s.hour <= 10);
  const afternoonSlots = daytimeSlots.filter((s) => s.hour >= 13 && s.hour <= 16);

  const morningSlotVals = finiteNumbers(morningSlots.map((s) => s.feels_like ?? s.temp));
  const afternoonSlotVals = finiteNumbers(afternoonSlots.map((s) => s.feels_like ?? s.temp));

  const morningFeels =
    morningSlotVals.length > 0
      ? Math.min(...morningSlotVals)
      : (day?.feels_min ?? day?.temp_min ?? null);
  const afternoonFeels =
    afternoonSlotVals.length > 0
      ? Math.max(...afternoonSlotVals)
      : (day?.feels_max ?? day?.temp_max ?? null);

  const effMin = (morningFeels ?? afternoonFeels ?? 12) + sensitivityOffset;
  const effMax = (afternoonFeels ?? morningFeels ?? 12) + sensitivityOffset;

  const slotTemps = finiteNumbers(daytimeSlots.map((s) => s.temp));
  const tempMin =
    typeof day?.temp_min === "number"
      ? day.temp_min
      : slotTemps.length > 0
        ? Math.min(...slotTemps)
        : morningFeels;
  const tempMax =
    typeof day?.temp_max === "number"
      ? day.temp_max
      : slotTemps.length > 0
        ? Math.max(...slotTemps)
        : afternoonFeels;

  const top = topForFeels(effMin);
  const afternoonTop = topForFeels(effMax);
  const hasLayeringShift = top !== afternoonTop && effMax - effMin >= 6;
  const layeringNote = hasLayeringShift
    ? `Ráno ${TOP_META[top].short}, odpoledne ${TOP_META[afternoonTop].short} — vrstvit!`
    : null;

  const precipHours = Array.isArray(day?.precip_hours)
    ? day.precip_hours
    : daytimeSlots
        .filter((s) => (s.precip_prob ?? 0) >= 45 || (s.precip_mm ?? 0) >= 0.2)
        .map((s) => s.hour);

  const snowHours = Array.isArray(day?.snow_hours)
    ? day.snow_hours
    : daytimeSlots
        .filter(
          (s) =>
            s.icon === "snow" ||
            (precipHours.includes(s.hour) && typeof s.temp === "number" && s.temp <= 1),
        )
        .map((s) => s.hour);

  const hasPrecipSource = Array.isArray(day?.precip_hours) || hourlySlots.length > 0;
  const hasPrecip = hasPrecipSource
    ? precipHours.length > 0
    : (day?.precip_prob ?? 0) >= 40 || (day?.precip_mm ?? 0) >= 1.0;

  const hasSnow =
    hasPrecip &&
    (snowHours.length > 0 || day?.icon === "snow" || (typeof tempMax === "number" && tempMax <= 1));
  const hasRain = hasPrecip && !hasSnow;
  const isStorm = day?.icon === "storm" || daytimeSlots.some((s) => s.icon === "storm");

  const maxSlotProb = Math.max(0, ...finiteNumbers(daytimeSlots.map((s) => s.precip_prob)));
  const heavyWet = (day?.precip_mm ?? 0) >= 2.5 || maxSlotProb >= 70;

  const maxWind = Math.max(
    day?.wind_max_kmh ?? 0,
    ...finiteNumbers(daytimeSlots.map((s) => s.wind_kmh)),
  );
  const isWindy = maxWind >= 28;
  const uvMax = day?.uv_index_max ?? 0;
  const isSunnyHot = effMax >= 24 || uvMax >= 5;

  const bottom: BottomLayerId =
    hasSnow || effMin <= 0 ? "snow-pants" : effMax >= 23 && effMin >= 16 ? "shorts" : "pants";

  const footwear: FootwearId =
    hasSnow || effMin <= 2 ? "winter-boots" : hasRain && heavyWet ? "rain-boots" : "sneakers";

  const accessories: AccessoryId[] = [];
  if (effMin <= 5) accessories.push("beanie");
  if (effMin <= 4) accessories.push("scarf");
  if (effMin <= 1 || hasSnow) accessories.push("gloves");
  if (hasRain) accessories.push(isWindy ? "raincoat" : "umbrella");
  if (isSunnyHot) accessories.push("sun-cap");
  if (uvMax >= 6 || (effMax >= 25 && day?.icon === "sun")) accessories.push("sunglasses");
  if (effMax >= 24) accessories.push("water-bottle");

  const mood: WeatherSceneMood = isStorm
    ? "storm"
    : hasSnow
      ? "snow"
      : hasRain
        ? "rain"
        : isWindy
          ? "wind"
          : day?.icon === "sun" || day?.icon === "partly-cloudy"
            ? "sun"
            : "cloudy";

  const precipSummary = buildPrecipSummary(hasPrecip, hasSnow, isStorm, precipHours, effMax);

  const rangeMin = tempMin !== null ? formatTempInt(tempMin) : formatTempInt(effMin);
  const rangeMax = tempMax !== null ? formatTempInt(tempMax) : formatTempInt(effMax);
  const rangeStr =
    rangeMin === rangeMax ? `${rangeMin} °C` : `${rangeMin} až ${rangeMax} °C`;

  const mainGarmentSentence = hasLayeringShift
    ? `Ráno na ${TOP_META[top].locative}, odpoledne stačí ${TOP_META[afternoonTop].accusative} (${rangeStr}).`
    : `Celý den je to na ${TOP_META[top].accusative} (${rangeStr}).`;

  const extraParts: string[] = [];
  if (hasRain && isWindy) {
    extraParts.push("Raději pláštěnku, bude foukat.");
  } else if (hasRain && heavyWet) {
    extraParts.push("Přibalte deštník a holínky.");
  } else if (hasRain) {
    extraParts.push("Přibalte deštník.");
  } else if (isWindy) {
    extraParts.push("Bude větrno.");
  }
  if (isSunnyHot) {
    extraParts.push("Nezapomeňte kšiltovku a pití.");
  }

  const localSummary = [mainGarmentSentence, precipSummary, ...extraParts].join(" ");

  const tiles: OutfitTile[] = [
    {
      id: top,
      category: "top",
      label: TOP_META[top].label,
      sublabel: hasLayeringShift ? `odpol. ${TOP_META[afternoonTop].short}` : undefined,
      tone: TOP_META[top].tone,
    },
    {
      id: bottom,
      category: "bottom",
      label: BOTTOM_META[bottom].label,
      tone: BOTTOM_META[bottom].tone,
    },
    {
      id: footwear,
      category: "shoes",
      label: FOOTWEAR_META[footwear].label,
      tone: FOOTWEAR_META[footwear].tone,
    },
    ...accessories.map((accId) => ({
      id: accId,
      category: "accessory" as const,
      label: ACCESSORY_META[accId].label,
      sublabel: ACCESSORY_META[accId].sublabel,
      tone: ACCESSORY_META[accId].tone,
    })),
  ];

  return {
    top,
    afternoonTop,
    bottom,
    footwear,
    accessories,
    hasRain,
    hasSnow,
    isWindy,
    isSunnyHot,
    mood,
    morningFeels,
    afternoonFeels,
    tempMin,
    tempMax,
    layeringNote,
    precipSummary,
    localSummary,
    tiles,
  };
}
