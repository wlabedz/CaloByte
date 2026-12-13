import { Meal } from './models';
import { DaySummary, sumMacros, sortByEatenAt, toDayKey } from './nutrition';

/** Ile kolejnych dni (od jutra) pokazuje plan w Historii. */
export const PLAN_DAYS = 7;

/**
 * Plan na kolejne dni, od jutra: każdy dzień, także pusty, żeby było gdzie coś zaplanować.
 * Zaplanowany posiłek to zwykły posiłek z datą w przyszłości; backend ich nie rozróżnia.
 */
export function upcomingDays(meals: readonly Meal[], today: Date, count = PLAN_DAYS): DaySummary[] {
  const byDay = new Map<string, Meal[]>();
  for (const meal of sortByEatenAt(meals)) {
    const key = toDayKey(meal.eaten_at);
    byDay.set(key, [...(byDay.get(key) ?? []), meal]);
  }
  return Array.from({ length: count }, (_, index) => {
    const date = toDayKey(
      new Date(today.getFullYear(), today.getMonth(), today.getDate() + index + 1),
    );
    const dayMeals = byDay.get(date) ?? [];
    return { date, meals: dayMeals, totals: sumMacros(dayMeals) };
  });
}

/** Klucz dnia `YYYY-MM-DD` z adresu (np. `?date=`), albo null, gdy to nie jest poprawna data. */
export function parseDayKey(value: string | null): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value ?? '');
  if (!match) {
    return null;
  }
  const [year, month, day] = match.slice(1).map(Number);
  const date = new Date(year, month - 1, day);
  return toDayKey(date) === value ? date : null;
}
