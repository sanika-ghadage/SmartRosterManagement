export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
export const WEEKDAYS_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
export const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export const CALENDAR_TYPE_LABELS: Record<string, string> = {
  DAYS_365: "365-Day (incl. Sun & Holidays)",
  DAILY_NO_HOLIDAYS: "Daily (excl. Holidays)",
  MON_SAT_NO_HOLIDAYS: "Mon–Sat (excl. Holidays)",
  MON_FRI_NO_HOLIDAYS: "Mon–Fri (excl. Holidays)",
  CUSTOM: "Custom Weekdays",
};

export const ROLE_LABELS: Record<string, string> = {
  ADMIN: "Administrator",
  OPERATIONS_MANAGER: "Operations Manager",
  POD_LEAD: "Pod Lead",
};

export function formatWeekday(dayIdx: number | null | undefined): string {
  if (dayIdx === null || dayIdx === undefined || dayIdx < 0 || dayIdx > 6) return "—";
  return WEEKDAYS[dayIdx];
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parts = iso.split("T")[0].split("-");
  if (parts.length !== 3) return iso;
  const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function getMonthDates(year: number, month: number): string[] {
  const days = new Date(year, month, 0).getDate();
  const out: string[] = [];
  for (let d = 1; d <= days; d++) {
    out.push(`${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`);
  }
  return out;
}

export function getDayWeekday(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  const jsDay = new Date(y, m - 1, d).getDay(); // 0=Sun
  return WEEKDAYS_SHORT[(jsDay + 6) % 7];
}

export function isSunday(iso: string): boolean {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).getDay() === 0;
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}
