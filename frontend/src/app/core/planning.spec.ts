import { buildMeal } from '../../testing/meal-fixtures';
import { toDayKey } from './nutrition';
import { parseDayKey, upcomingDays } from './planning';

describe('planning', () => {
  const today = new Date(2026, 11, 30, 18, 0);

  it('lists the next days from tomorrow, empty ones included, across the year end', () => {
    const meals = [
      buildMeal({ id: 'past', eaten_at: new Date(2026, 11, 29, 12).toISOString() }),
      buildMeal({ id: 'today', eaten_at: new Date(2026, 11, 30, 20).toISOString() }),
      buildMeal({
        id: 'b',
        eaten_at: new Date(2027, 0, 1, 19).toISOString(),
        total_kcal: 700,
      }),
      buildMeal({ id: 'a', eaten_at: new Date(2027, 0, 1, 8).toISOString(), total_kcal: 300 }),
      buildMeal({ id: 'far', eaten_at: new Date(2027, 0, 20, 8).toISOString() }),
    ];

    const days = upcomingDays(meals, today, 3);

    expect(days.map((day) => day.date)).toEqual(['2026-12-31', '2027-01-01', '2027-01-02']);
    expect(days[0].meals).toEqual([]);
    expect(days[1].meals.map((meal) => meal.id)).toEqual(['a', 'b']);
    expect(days[1].totals.kcal).toBe(1000);
  });

  it('parses only real calendar days', () => {
    expect(toDayKey(parseDayKey('2027-01-05') ?? new Date(0))).toBe('2027-01-05');
    expect(parseDayKey('2026-02-31')).toBeNull();
    expect(parseDayKey('jutro')).toBeNull();
    expect(parseDayKey(null)).toBeNull();
  });
});
