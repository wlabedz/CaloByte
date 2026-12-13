import { Activity, MEAL_TYPE_LABELS, Meal, MealType } from './models';

/** Jeden słupek bilansu dnia; `from` i `to` to poziom dostępnych kcal przed krokiem i po nim. */
export interface BalanceStep {
  kind: 'target' | 'activity' | MealType | 'left' | 'over';
  label: string;
  from: number;
  to: number;
}

/**
 * Kroki od celu do tego, co zostało: aktywności podnoszą poziom, posiłki go obniżają.
 * Wpisy są zsumowane (aktywność razem, posiłki według typu), więc słupków jest najwyżej sześć.
 */
export function dayBalance(
  target: number,
  activities: readonly Activity[],
  meals: readonly Meal[],
): BalanceStep[] {
  const steps: BalanceStep[] = [{ kind: 'target', label: 'Cel', from: 0, to: target }];
  let level = target;
  const add = (kind: BalanceStep['kind'], label: string, change: number) => {
    if (change !== 0) {
      steps.push({ kind, label, from: level, to: level + change });
      level += change;
    }
  };

  add(
    'activity',
    'Ruch',
    activities.reduce((sum, activity) => sum + activity.kcal, 0),
  );
  for (const type of Object.keys(MEAL_TYPE_LABELS) as MealType[]) {
    const eaten = meals
      .filter((meal) => meal.meal_type === type)
      .reduce((sum, meal) => sum + meal.total_kcal, 0);
    add(type, MEAL_TYPE_LABELS[type], -eaten);
  }

  steps.push(
    level < 0
      ? { kind: 'over', label: 'Ponad cel', from: 0, to: level }
      : { kind: 'left', label: 'Zostało', from: 0, to: level },
  );
  return steps;
}
