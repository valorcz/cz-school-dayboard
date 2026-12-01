import type { WeatherDaily } from "./types";

export const HOUR_SLOT_LABELS: Record<number, string> = {
  7: "Ráno",
  10: "Dopoledne",
  13: "Poledne",
  16: "Odpoledne",
  19: "Večer",
  22: "Noc",
};

export interface PackingHint {
  icon: string;
  text: string;
  tone: "cold" | "mild" | "warm" | "rain" | "wind";
}

export function formatTemp(value: number | null | undefined): string {
  if (typeof value !== "number" || Number.isNaN(value)) return "—";
  const rounded = Math.round(value);
  return `${rounded === 0 ? 0 : rounded}°`;
}

export function panelMoodClass(icon?: string | null): string {
  if (icon === "sun") return "panel-mood-sun";
  if (icon === "moon") return "panel-mood-night";
  if (icon === "rain") return "panel-mood-rain";
  if (icon === "snow") return "panel-mood-snow";
  if (icon === "storm") return "panel-mood-storm";
  return "panel-mood-cloudy";
}

export function derivePackingHints(day: WeatherDaily | null | undefined): PackingHint[] {
  if (!day) return [];
  const hints: PackingHint[] = [];
  const feelsMin = day.feels_min ?? day.temp_min;
  const tempMax = day.temp_max;

  if (typeof feelsMin === "number") {
    if (feelsMin <= -5) {
      hints.push({
        icon: "coat",
        text: "Arktická výbava: čepice, rukavice a teplá bunda",
        tone: "cold",
      });
    } else if (feelsMin <= 4) {
      hints.push({
        icon: "coat",
        text: "Zimní bunda a šála",
        tone: "cold",
      });
    } else if (feelsMin <= 13) {
      hints.push({
        icon: "coat",
        text: "Přechodová bunda nebo mikina",
        tone: "mild",
      });
    }
  }

  if (typeof tempMax === "number" && tempMax >= 24) {
    hints.push({
      icon: "sun",
      text: "Kšiltovka a dostatek pití",
      tone: "warm",
    });
  }

  const precipProb = day.precip_prob ?? 0;
  const precipMm = day.precip_mm ?? 0;
  if (precipProb >= 40 || precipMm >= 1.0) {
    if (day.icon === "snow") {
      hints.push({
        icon: "snow",
        text: "Nepromokavé boty na sníh",
        tone: "rain",
      });
    } else {
      hints.push({
        icon: "umbrella",
        text: "Deštník nebo pláštěnka do batohu",
        tone: "rain",
      });
    }
  }

  if (typeof day.wind_max_kmh === "number" && day.wind_max_kmh >= 30) {
    hints.push({
      icon: "wind",
      text: "Fouká vítr — hodí se větrovka",
      tone: "wind",
    });
  }

  return hints;
}
