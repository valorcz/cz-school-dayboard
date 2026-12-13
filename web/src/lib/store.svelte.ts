import { toIsoDate } from "./dates";
import { getAutoDayPhase, type DayPhase, type TabId } from "./dayPhase";
import type { DashboardData } from "./types";

const THEME_KEY = "edookit_theme";
const POLL_MS = 5 * 60 * 1000;
const VISIBILITY_COOLDOWN_MS = 60 * 1000;

export type ThemeChoice = "light" | "dark" | null;

class DashboardStore {
  now = $state(new Date());
  data = $state<DashboardData | null>(null);
  loading = $state(true);
  refreshing = $state(false);
  error = $state<string | null>(null);
  lastLoadedAt = $state<Date | null>(null);
  theme = $state<ThemeChoice>(null);
  activeTab = $state<TabId>("now");
  phaseOverride = $state<DayPhase | "auto">("auto");
  private _inFlight = false;

  todayIso = $derived(toIsoDate(this.now));
  schoolLabel = $derived(this.data?.school_name || this.data?.school || "Škola");
  cityName = $derived(
    this.data?.weather?.city ?? this.data?.weather?.open_meteo?.city ?? "",
  );
  familyCalendarName = $derived(this.data?.family_calendar?.name || "Rodinný kalendář");
  effectivePhase = $derived<DayPhase>(
    this.phaseOverride === "auto" ? getAutoDayPhase(this.now.getHours()) : this.phaseOverride,
  );

  isDarkActive = $derived.by(() => {
    if (this.theme === "dark") return true;
    if (this.theme === "light") return false;
    return typeof window !== "undefined"
      ? window.matchMedia("(prefers-color-scheme: dark)").matches
      : false;
  });

  isStale = $derived.by(() => {
    const synced = this.data?.synced_at;
    if (!synced) return false;
    const syncedMs = Date.parse(synced);
    if (Number.isNaN(syncedMs)) return false;
    return this.now.getTime() - syncedMs > 14 * 60 * 60 * 1000;
  });

  initTheme(): void {
    try {
      const saved = localStorage.getItem(THEME_KEY);
      if (saved === "light" || saved === "dark") {
        this.applyTheme(saved);
        return;
      }
    } catch {
      // ignore storage access issues
    }
    this.applyTheme(null);
  }

  applyTheme(next: ThemeChoice): void {
    this.theme = next;
    if (typeof document === "undefined") return;
    if (next === "light" || next === "dark") {
      document.documentElement.setAttribute("data-theme", next);
    } else {
      document.documentElement.removeAttribute("data-theme");
    }
  }

  toggleTheme(): void {
    const next: ThemeChoice = this.isDarkActive ? "light" : "dark";
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch {
      // ignore storage access issues
    }
    this.applyTheme(next);
  }

  async refresh(): Promise<void> {
    if (this._inFlight) return;
    this._inFlight = true;
    this.refreshing = true;
    try {
      const res = await fetch(`./data.json?t=${Date.now()}`, { cache: "no-store" });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} při načítání data.json`);
      }
      const json = (await res.json()) as DashboardData;
      this.data = json;
      this.error = null;
      this.lastLoadedAt = new Date();
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      this.error = msg;
    } finally {
      this.loading = false;
      this.refreshing = false;
      this._inFlight = false;
    }
  }

  start(): () => void {
    this.initTheme();
    void this.refresh();

    const clockTimer = window.setInterval(() => {
      this.now = new Date();
    }, 1000);

    const pollTimer = window.setInterval(() => {
      void this.refresh();
    }, POLL_MS);

    const onVisibility = () => {
      this.now = new Date();
      if (document.visibilityState === "visible") {
        const lastMs = this.lastLoadedAt?.getTime() ?? 0;
        if (Date.now() - lastMs >= VISIBILITY_COOLDOWN_MS) {
          void this.refresh();
        }
      }
    };

    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      window.clearInterval(clockTimer);
      window.clearInterval(pollTimer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }
}

export const dashboard = new DashboardStore();
