import { buildMeal, daysAgo } from '../../testing/meal-fixtures';
import { toDayKey } from './nutrition';
import {
  averageTotals,
  dailySeries,
  energySplit,
  isWithinTarget,
  kcalByMealType,
  lastDaysRange,
  niceTicks,
} from './stats';

describe('lastDaysRange', () => {
  it('covers whole local days up to and including today', () => {
    const now = new Date(2026, 11, 12, 15, 30);

    const range = lastDaysRange(7, now);

    expect(range.from).toEqual(new Date(2026, 11, 6));
    expect(range.to).toEqual(new Date(2026, 11, 13));
  });

  it('counts calendar days across a DST change', () => {
    // W Polsce 29 marca 2026 doba ma 23 godziny.
    const range = lastDaysRange(3, new Date(2026, 2, 30, 12));

    expect(toDayKey(range.from)).toBe('2026-03-28');
    expect(dailySeries([], range).map((day) => day.date)).toEqual([
      '2026-03-28',
      '2026-03-29',
      '2026-03-30',
    ]);
  });
});

describe('dailySeries', () => {
  it('returns every day of the range, with zeros on days without meals', () => {
    const meals = [
      buildMeal({ id: '1', eaten_at: daysAgo(0, 8).toISOString(), total_kcal: 300 }),
      buildMeal({ id: '2', eaten_at: daysAgo(0, 19).toISOString(), total_kcal: 700 }),
      buildMeal({ id: '3', eaten_at: daysAgo(2, 13).toISOString(), total_kcal: 600 }),
    ];

    const series = dailySeries(meals, lastDaysRange(3));

    expect(series.map((day) => [day.date, day.totals.kcal, day.mealCount])).toEqual([
      [toDayKey(daysAgo(2)), 600, 1],
      [toDayKey(daysAgo(1)), 0, 0],
      [toDayKey(daysAgo(0)), 1000, 2],
    ]);
  });
});

describe('energySplit', () => {
  it('weights grams by kcal per gram (4 / 9 / 4)', () => {
    const split = energySplit({ protein: 25, fat: 0, carbs: 25 });

    expect(split).toEqual({ protein: 0.5, fat: 0, carbs: 0.5 });
    expect(energySplit({ protein: 10, fat: 10, carbs: 10 })?.fat).toBeCloseTo(9 / 17);
  });

  it('is null when there is no energy', () => {
    expect(energySplit({ protein: 0, fat: 0, carbs: 0 })).toBeNull();
  });
});

describe('isWithinTarget', () => {
  it('accepts up to 10% off the target either way', () => {
    expect(isWithinTarget(1650, 1500)).toBe(true);
    expect(isWithinTarget(1350, 1500)).toBe(true);
    expect(isWithinTarget(1651, 1500)).toBe(false);
    expect(isWithinTarget(0, 0)).toBe(false);
  });
});

describe('averageTotals', () => {
  it('averages each macro over the given days', () => {
    const series = dailySeries(
      [
        buildMeal({
          id: '1',
          eaten_at: daysAgo(1).toISOString(),
          total_kcal: 800,
          total_protein: 40,
        }),
        buildMeal({
          id: '2',
          eaten_at: daysAgo(0).toISOString(),
          total_kcal: 400,
          total_protein: 20,
        }),
      ],
      lastDaysRange(2),
    );

    expect(averageTotals(series)).toMatchObject({ kcal: 600, protein: 30 });
    expect(averageTotals([])).toBeNull();
  });
});

describe('niceTicks', () => {
  it('uses round steps and reaches the maximum', () => {
    expect(niceTicks(2310)).toEqual([0, 1000, 2000, 3000]);
    expect(niceTicks(1575)).toEqual([0, 500, 1000, 1500, 2000]);
    expect(niceTicks(2000)).toEqual([0, 500, 1000, 1500, 2000]);
    expect(niceTicks(0)).toEqual([0]);
  });
});

describe('kcalByMealType', () => {
  it('splits calories by meal type in the order of the day, skipping empty types', () => {
    const slices = kcalByMealType([
      buildMeal({ id: '1', meal_type: 'dinner', total_kcal: 600 }),
      buildMeal({ id: '2', meal_type: 'breakfast', total_kcal: 300 }),
      buildMeal({ id: '3', meal_type: 'breakfast', total_kcal: 300 }),
    ]);

    expect(slices).toEqual([
      { type: 'breakfast', kcal: 600, mealCount: 2, share: 0.5 },
      { type: 'dinner', kcal: 600, mealCount: 1, share: 0.5 },
    ]);
  });

  it('is empty without calories', () => {
    expect(kcalByMealType([])).toEqual([]);
  });
});
