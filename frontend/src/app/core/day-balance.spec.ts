import { buildActivity } from '../../testing/activity-fixtures';
import { buildMeal } from '../../testing/meal-fixtures';
import { dayBalance } from './day-balance';

describe('dayBalance', () => {
  it('raises the goal by activities, then takes away meals in the order of the day', () => {
    const steps = dayBalance(
      2000,
      [buildActivity({ id: 'a1', kcal: 200 }), buildActivity({ id: 'a2', kcal: 100 })],
      [
        buildMeal({ id: '1', meal_type: 'dinner', total_kcal: 600 }),
        buildMeal({ id: '2', meal_type: 'breakfast', total_kcal: 300 }),
        buildMeal({ id: '3', meal_type: 'breakfast', total_kcal: 100 }),
      ],
    );

    expect(steps).toEqual([
      { kind: 'target', label: 'Cel', from: 0, to: 2000 },
      { kind: 'activity', label: 'Ruch', from: 2000, to: 2300 },
      { kind: 'breakfast', label: 'Śniadanie', from: 2300, to: 1900 },
      { kind: 'dinner', label: 'Kolacja', from: 1900, to: 1300 },
      { kind: 'left', label: 'Zostało', from: 0, to: 1300 },
    ]);
  });

  it('ends below zero when more was eaten than allowed', () => {
    const steps = dayBalance(500, [], [buildMeal({ id: '1', total_kcal: 700 })]);

    expect(steps.at(-1)).toEqual({ kind: 'over', label: 'Ponad cel', from: 0, to: -200 });
  });
});
