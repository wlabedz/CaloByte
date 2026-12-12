import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { TEST_TARGETS, buildMeal, daysAgo } from '../../../testing/meal-fixtures';
import { MealRange, MealRepository } from '../../core/data/meal-repository';
import { StatsComponent } from './stats.component';

describe('StatsComponent', () => {
  let element: HTMLElement;
  let fixture: ReturnType<typeof TestBed.createComponent<StatsComponent>>;
  let getMeals: ReturnType<
    typeof vi.fn<(range?: MealRange) => ReturnType<MealRepository['getMeals']>>
  >;

  beforeEach(async () => {
    // TEST_TARGETS: 1500 kcal. Wczoraj 1450 (w normie), przedwczoraj 900, dziś 300.
    const meals = [
      buildMeal({
        id: '1',
        meal_type: 'breakfast',
        eaten_at: daysAgo(0, 8).toISOString(),
        total_kcal: 300,
      }),
      buildMeal({ id: '2', eaten_at: daysAgo(1, 13).toISOString(), total_kcal: 1450 }),
      buildMeal({ id: '3', eaten_at: daysAgo(2, 13).toISOString(), total_kcal: 900 }),
    ];
    getMeals = vi.fn(() => of(meals));

    await TestBed.configureTestingModule({
      imports: [StatsComponent],
      providers: [
        { provide: MealRepository, useValue: { getTargets: () => of(TEST_TARGETS), getMeals } },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(StatsComponent);
    element = fixture.nativeElement;
    await fixture.whenStable();
  });

  const tileText = (index: number) =>
    element.querySelectorAll('.tile')[index]?.textContent?.replace(/\s+/g, ' ') ?? '';

  it('loads the last 7 days by default', () => {
    const range = getMeals.mock.calls[0][0]!;

    expect((range.to.getTime() - range.from.getTime()) / 86_400_000).toBeCloseTo(7, 0);
  });

  it('summarizes finished days against the target', () => {
    expect(tileText(0)).toMatch(/1\D?175 kcal/);
    expect(tileText(1)).toContain('1 z 2');
    expect(tileText(2)).toContain('3 z 7');
  });

  it('draws one bar per day with meals and the target line', () => {
    expect(element.querySelectorAll('app-kcal-chart .bar')).toHaveLength(3);
    expect(element.querySelector('app-kcal-chart .target text')?.textContent).toContain('Cel');
  });

  it('lists every day of the range in the table, newest first', () => {
    const rows = element.querySelectorAll('tbody tr');

    expect(rows).toHaveLength(7);
    expect(rows[0].textContent).toContain('300 kcal');
    expect(rows[3].textContent).toContain('Brak wpisów');
  });

  it('refetches meals when the range changes', async () => {
    const button = Array.from(element.querySelectorAll<HTMLButtonElement>('.toggle button')).find(
      (candidate) => candidate.textContent?.includes('30'),
    )!;

    button.click();
    await fixture.whenStable();

    expect(getMeals).toHaveBeenCalledTimes(2);
    expect(element.querySelectorAll('tbody tr')).toHaveLength(30);
    expect(button.getAttribute('aria-pressed')).toBe('true');
  });

  it('shows the tooltip for the day picked with the keyboard', async () => {
    const chart = element.querySelector<HTMLElement>('app-kcal-chart .chart')!;

    chart.dispatchEvent(new FocusEvent('focus'));
    chart.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }));
    await fixture.whenStable();

    const tooltip = element.querySelector('.tooltip-card')?.textContent?.replace(/\s+/g, ' ');
    expect(tooltip).toMatch(/1\D?450 kcal/);
    expect(tooltip).toContain('97% celu');
  });

  it('shows the share of calories per meal type in the pie chart', async () => {
    // 300 kcal śniadania i 2350 kcal obiadów z 2650 kcal łącznie
    const legend = Array.from(element.querySelectorAll('app-meal-donut .legend li'), (item) =>
      item.textContent?.replace(/\s+/g, ' ').trim(),
    );
    expect(element.querySelectorAll('app-meal-donut .slice')).toHaveLength(2);
    expect(legend[0]).toMatch(/Śniadanie\s*11%/);
    expect(legend[1]).toMatch(/Obiad\s*89%/);

    element
      .querySelector<HTMLElement>('app-meal-donut .legend li')!
      .dispatchEvent(new FocusEvent('focus'));
    await fixture.whenStable();

    expect(element.querySelector('app-meal-donut .center')?.textContent).toContain('Śniadanie');
  });
});
