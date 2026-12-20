import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { TEST_TARGETS, buildMeal, daysAgo } from '../../../testing/meal-fixtures';
import { MealRepository } from '../../core/data/meal-repository';
import { toDayKey } from '../../core/nutrition';
import { ToastService } from '../../core/toast.service';
import { HistoryComponent } from './history.component';

describe('HistoryComponent', () => {
  let element: HTMLElement;
  let fixture: ComponentFixture<HistoryComponent>;
  const deleteMeal = vi.fn(() => of(undefined));

  beforeEach(async () => {
    const meals = [
      buildMeal({ id: '1', eaten_at: daysAgo(0, 8).toISOString(), total_kcal: 300 }),
      buildMeal({ id: '2', eaten_at: daysAgo(1, 13).toISOString(), total_kcal: 500 }),
      buildMeal({ id: '3', eaten_at: daysAgo(1, 19).toISOString(), total_kcal: 300 }),
      buildMeal({ id: '4', eaten_at: daysAgo(2, 13).toISOString(), total_kcal: 600 }),
      buildMeal({
        id: 'plan',
        name: 'Zaplanowany obiad',
        eaten_at: daysAgo(-2, 13).toISOString(),
        total_kcal: 650,
      }),
    ];
    deleteMeal.mockClear();

    await TestBed.configureTestingModule({
      imports: [HistoryComponent],
      providers: [
        provideRouter([]),
        {
          provide: MealRepository,
          useValue: { getTargets: () => of(TEST_TARGETS), getMeals: () => of(meals), deleteMeal },
        },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(HistoryComponent);
    element = fixture.nativeElement;
    await fixture.whenStable();
  });

  it('shows one card per day, starting with today', () => {
    const days = Array.from(element.querySelectorAll('.day'));

    expect(days.map((day) => day.querySelector('time')?.getAttribute('datetime'))).toEqual([
      toDayKey(daysAgo(0)),
      toDayKey(daysAgo(1)),
      toDayKey(daysAgo(2)),
    ]);
    expect(days[0].querySelector('.day-name')?.textContent).toContain('Dzisiaj');
  });

  it('averages calories over finished days only', () => {
    // wczoraj 800 kcal, przedwczoraj 600 kcal; dzisiejsze 300 kcal nie wchodzi do średniej
    expect(element.querySelector('.trend')?.textContent?.replace(/\s+/g, ' ')).toContain(
      'Średnio 700 kcal',
    );
  });

  it('plans the next seven days and keeps future meals out of the past list', () => {
    const planDays = Array.from(element.querySelectorAll('.plan-day'));

    expect(planDays).toHaveLength(7);
    expect(planDays[0].querySelector('time')?.getAttribute('datetime')).toBe(toDayKey(daysAgo(-1)));
    expect(planDays[0].textContent).toContain('Nic nie zaplanowano');
    expect(planDays[1].textContent).toContain('Zaplanowany obiad');
    expect(planDays[1].textContent).toMatch(/650\s*\/\s*1\D?500 kcal/);
    expect(element.querySelector('.days')?.textContent).not.toContain('Zaplanowany obiad');
  });

  it('links every planned day to the add-meal form with its date', () => {
    const link = element.querySelectorAll<HTMLAnchorElement>('.plan-add')[1];

    expect(link.getAttribute('href')).toContain(`/meals/new?date=${toDayKey(daysAgo(-2))}`);
  });

  it('removes a planned meal after the undo window', async () => {
    element.querySelector<HTMLButtonElement>('.remove-button')?.click();
    await fixture.whenStable();

    expect(element.querySelector('.plan')?.textContent).not.toContain('Zaplanowany obiad');
    expect(deleteMeal).not.toHaveBeenCalled();

    const toasts = TestBed.inject(ToastService);
    toasts.dismiss(toasts.toasts()[0].id);
    await fixture.whenStable();

    expect(deleteMeal).toHaveBeenCalledWith('plan');
  });
});
