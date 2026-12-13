import { describe, expect, test } from "bun:test";
import { deriveKidOutfit } from "../src/lib/outfit";
import type { WeatherDaily, WeatherHourSlot } from "../src/lib/types";

function makeDaily(overrides: Partial<WeatherDaily>): WeatherDaily {
  return {
    date: "2026-12-13",
    weather_code: 3,
    label: "Zataženo",
    icon: "cloudy",
    temp_min: 1,
    temp_max: 5,
    feels_min: -2,
    feels_max: 2,
    precip_mm: 0,
    precip_prob: 10,
    wind_max_kmh: 12,
    uv_index_max: 1,
    ...overrides,
  };
}

function makeSlot(hour: number, overrides: Partial<WeatherHourSlot> = {}): WeatherHourSlot {
  return {
    hour,
    time: `2026-12-13T${String(hour).padStart(2, "0")}:00`,
    temp: 3,
    feels_like: 0,
    precip_prob: 10,
    precip_mm: 0,
    weather_code: 3,
    label: "Zataženo",
    icon: "cloudy",
    wind_kmh: 10,
    ...overrides,
  };
}

describe("outfit: deriveKidOutfit", () => {
  test("freezing snow day picks arctic parka, snow pants, winter boots, and snow summary", () => {
    const day = makeDaily({
      icon: "snow",
      temp_min: -7,
      temp_max: -2,
      feels_min: -11,
      feels_max: -5,
      precip_mm: 3.2,
      precip_prob: 85,
      precip_hours: [8, 9, 13],
      snow_hours: [8, 9, 13],
    });
    const slots = [
      makeSlot(7, { temp: -7, feels_like: -11, icon: "snow", precip_prob: 80 }),
      makeSlot(13, { temp: -2, feels_like: -5, icon: "snow", precip_prob: 70 }),
    ];

    const plan = deriveKidOutfit(day, slots)!;
    expect(plan.top).toBe("arctic-coat");
    expect(plan.bottom).toBe("snow-pants");
    expect(plan.footwear).toBe("winter-boots");
    expect(plan.accessories).toEqual(["beanie", "scarf", "gloves"]);
    expect(plan.hasSnow).toBe(true);
    expect(plan.mood).toBe("snow");
    expect(plan.localSummary).toContain("teplou péřovku");
    expect(plan.localSummary).toContain("sněžení");
  });

  test("cold rainy calm day with morning rain chooses winter coat, umbrella, and morning timing", () => {
    const day = makeDaily({
      icon: "rain",
      temp_min: 0,
      temp_max: 4,
      feels_min: -2,
      feels_max: 2,
      precip_mm: 1.2,
      precip_prob: 65,
      wind_max_kmh: 14,
      precip_hours: [8, 9],
      snow_hours: [],
    });
    const slots = [
      makeSlot(7, { temp: 1, feels_like: -2, icon: "cloudy", precip_prob: 20 }),
      makeSlot(13, { temp: 4, feels_like: 2, icon: "cloudy", precip_prob: 15 }),
    ];

    const plan = deriveKidOutfit(day, slots)!;
    expect(plan.top).toBe("winter-coat");
    expect(plan.footwear).toBe("winter-boots");
    expect(plan.accessories).toContain("umbrella");
    expect(plan.accessories).not.toContain("raincoat");
    expect(plan.hasRain).toBe(true);
    expect(plan.mood).toBe("rain");
    expect(plan.precipSummary).toBe("Ráno kolem 8. hodiny déšť.");
    expect(plan.localSummary).toContain("zimní bundu");
    expect(plan.localSummary).toContain("Ráno kolem 8. hodiny déšť.");
  });

  test("mild heavy rainy windy day swaps umbrella for raincoat and equips rain boots", () => {
    const day = makeDaily({
      icon: "rain",
      temp_min: 8,
      temp_max: 13,
      feels_min: 7,
      feels_max: 11,
      precip_mm: 6.4,
      precip_prob: 90,
      wind_max_kmh: 34,
      precip_hours: [13, 14, 15],
      snow_hours: [],
    });
    const slots = [
      makeSlot(7, { temp: 8, feels_like: 7, wind_kmh: 24, precip_prob: 20 }),
      makeSlot(13, { temp: 12, feels_like: 10, wind_kmh: 34, icon: "rain", precip_prob: 85 }),
    ];

    const plan = deriveKidOutfit(day, slots)!;
    expect(plan.top).toBe("spring-jacket");
    expect(plan.footwear).toBe("rain-boots");
    expect(plan.isWindy).toBe(true);
    expect(plan.accessories).toContain("raincoat");
    expect(plan.accessories).not.toContain("umbrella");
    expect(plan.precipSummary).toBe("Odpoledne déšť.");
    expect(plan.localSummary).toContain("pláštěnku");
  });

  test("spring day with large morning-to-afternoon temperature swing emits layering advice", () => {
    const day = makeDaily({
      icon: "sun",
      temp_min: 4,
      temp_max: 18,
      feels_min: 3,
      feels_max: 18,
      precip_mm: 0,
      precip_prob: 5,
      wind_max_kmh: 10,
      precip_hours: [],
      snow_hours: [],
    });
    const slots = [
      makeSlot(7, { temp: 4, feels_like: 3, icon: "sun", precip_prob: 0 }),
      makeSlot(13, { temp: 17, feels_like: 17, icon: "sun", precip_prob: 0 }),
    ];

    const plan = deriveKidOutfit(day, slots)!;
    expect(plan.top).toBe("winter-coat");
    expect(plan.afternoonTop).toBe("hoodie");
    expect(plan.layeringNote).toContain("vrstvit");
    expect(plan.localSummary).toContain("Ráno na zimní bundu");
    expect(plan.localSummary).toContain("odpoledne stačí mikinu");
  });

  test("hot sunny high-UV day recommends t-shirt, shorts, sneakers, sun cap, sunglasses, and water bottle", () => {
    const day = makeDaily({
      icon: "sun",
      temp_min: 21,
      temp_max: 29,
      feels_min: 21,
      feels_max: 30,
      precip_mm: 0,
      precip_prob: 0,
      wind_max_kmh: 8,
      uv_index_max: 7.2,
      precip_hours: [],
      snow_hours: [],
    });
    const slots = [
      makeSlot(7, { temp: 21, feels_like: 21, icon: "sun", precip_prob: 0 }),
      makeSlot(13, { temp: 29, feels_like: 30, icon: "sun", precip_prob: 0 }),
    ];

    const plan = deriveKidOutfit(day, slots)!;
    expect(plan.top).toBe("tshirt");
    expect(plan.bottom).toBe("shorts");
    expect(plan.footwear).toBe("sneakers");
    expect(plan.accessories).toEqual(["sun-cap", "sunglasses", "water-bottle"]);
    expect(plan.mood).toBe("sun");
    expect(plan.localSummary).toContain("tričko");
    expect(plan.localSummary).toContain("kšiltovku a pití");
  });

  test("returns null when both daily and hourly data are absent", () => {
    expect(deriveKidOutfit(null, [])).toBeNull();
  });
});
