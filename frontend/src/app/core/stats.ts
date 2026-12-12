import { MealRange } from './data/meal-repository';
import { DailyTargets, MEAL_TYPE_LABELS, Meal, MealType } from './models';
import { MacroTotals, sumMacros, toDayKey } from './nutrition';

/** Jeden dzień zakresu statystyk; dzień bez posiłków ma zerowe sumy i `mealCount` 0. */
export interface DayStat {
  /** Data lokalna w formacie YYYY-MM-DD. */
  date: string;
  totals: MacroTotals;
  mealCount: number;
}

/** Udział białka, tłuszczów i węglowodanów w energii z makroskładników (ułamki, suma 1). */
export interface EnergySplit {
  protein: number;
  fat: number;
  carbs: number;
}

/** Ile kcal daje 1 g makroskładnika (współczynniki Atwatera). */
const KCAL_PER_GRAM = { protein: 4, fat: 9, carbs: 4 } as const;

/** Dzień mieści się w normie, gdy kalorie odbiegają od celu najwyżej o tyle (ułamek celu). */
export const TARGET_TOLERANCE = 0.1;

function startOfDay(date: Date, offsetDays = 0): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + offsetDays);
}

/**
 * Ostatnie `days` dni łącznie z dzisiejszym, od lokalnej północy. Kolejne dni liczymy z daty
 * kalendarzowej, a nie dodając 24 h, bo przy zmianie czasu doba ma 23 albo 25 godzin.
 */
export function lastDaysRange(days: number, now = new Date()): MealRange {
  return { from: startOfDay(now, 1 - days), to: startOfDay(now, 1) };
}

/** Wszystkie dni zakresu chronologicznie, także te bez posiłków. */
export function dailySeries(meals: readonly Meal[], range: MealRange): DayStat[] {
  const mealsByDay = new Map<string, Meal[]>();
  for (const meal of meals) {
    const key = toDayKey(meal.eaten_at);
    mealsByDay.set(key, [...(mealsByDay.get(key) ?? []), meal]);
  }

  const series: DayStat[] = [];
  for (let day = startOfDay(range.from); day < range.to; day = startOfDay(day, 1)) {
    const dayMeals = mealsByDay.get(toDayKey(day)) ?? [];
    series.push({ date: toDayKey(day), totals: sumMacros(dayMeals), mealCount: dayMeals.length });
  }
  return series;
}

/** `null`, gdy makra nie dają żadnej energii (np. brak posiłków). */
export function energySplit(
  macros: Pick<DailyTargets, 'protein' | 'fat' | 'carbs'>,
): EnergySplit | null {
  const protein = macros.protein * KCAL_PER_GRAM.protein;
  const fat = macros.fat * KCAL_PER_GRAM.fat;
  const carbs = macros.carbs * KCAL_PER_GRAM.carbs;
  const total = protein + fat + carbs;
  return total > 0 ? { protein: protein / total, fat: fat / total, carbs: carbs / total } : null;
}

export function isWithinTarget(kcal: number, target: number): boolean {
  return target > 0 && Math.abs(kcal - target) <= target * TARGET_TOLERANCE;
}

/** Średnie dzienne makra z podanych dni; `null` dla pustej listy. */
export function averageTotals(days: readonly DayStat[]): MacroTotals | null {
  if (days.length === 0) {
    return null;
  }
  const sum = days.reduce<MacroTotals>(
    (acc, day) => ({
      kcal: acc.kcal + day.totals.kcal,
      protein: acc.protein + day.totals.protein,
      fat: acc.fat + day.totals.fat,
      carbs: acc.carbs + day.totals.carbs,
      fiber: acc.fiber + day.totals.fiber,
    }),
    { kcal: 0, protein: 0, fat: 0, carbs: 0, fiber: 0 },
  );
  return {
    kcal: sum.kcal / days.length,
    protein: sum.protein / days.length,
    fat: sum.fat / days.length,
    carbs: sum.carbs / days.length,
    fiber: sum.fiber / days.length,
  };
}

/** Okrągłe podziałki osi od 0 (krok 1, 2, 2,5 albo 5 × 10ⁿ), ostatnia nie mniejsza niż `max`. */
export function niceTicks(max: number, approxCount = 4): number[] {
  if (!(max > 0)) {
    return [0];
  }
  const rough = max / approxCount;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const normalized = rough / magnitude;
  const factor = [1, 2, 2.5, 5].find((step) => normalized <= step) ?? 10;
  const step = factor * magnitude;
  const count = Math.ceil(max / step - 1e-9);
  return Array.from({ length: count + 1 }, (_, index) => index * step);
}

/** Kalorie z jednego typu posiłku w zakresie i ich udział w całości. */
export interface MealTypeShare {
  type: MealType;
  kcal: number;
  mealCount: number;
  /** Ułamek wszystkich kalorii z zakresu (0–1). */
  share: number;
}

/** Podział kalorii na śniadania, obiady i kolacje, w kolejności dnia; pomija typy bez kalorii. */
export function kcalByMealType(meals: readonly Meal[]): MealTypeShare[] {
  const total = meals.reduce((sum, meal) => sum + meal.total_kcal, 0);
  if (total <= 0) {
    return [];
  }
  return (Object.keys(MEAL_TYPE_LABELS) as MealType[])
    .map((type) => {
      const ofType = meals.filter((meal) => meal.meal_type === type);
      const kcal = ofType.reduce((sum, meal) => sum + meal.total_kcal, 0);
      return { type, kcal, mealCount: ofType.length, share: kcal / total };
    })
    .filter((slice) => slice.kcal > 0);
}
