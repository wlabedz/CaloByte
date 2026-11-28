import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import { MealRepository } from '../../core/data/meal-repository';
import { ProductRepository } from '../../core/data/product-repository';
import { MealEstimate } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { AddMealComponent, mealTypeAt } from './add-meal.component';

const ESTIMATE: MealEstimate = {
  name: 'Owsianka z bananem',
  items: [
    {
      ingredient_name: 'Płatki owsiane',
      weight_g: 60,
      kcal: 225,
      protein: 7.9,
      fat: 3.9,
      carbs: 35.2,
      fiber: 6.1,
    },
    {
      ingredient_name: 'Banan',
      weight_g: 120,
      kcal: 107,
      protein: 1.3,
      fat: 0.4,
      carbs: 27.4,
      fiber: 3.1,
    },
  ],
};

describe('AddMealComponent', () => {
  const parseMeal = vi.fn();
  const createMeal = vi.fn();
  let fixture: ComponentFixture<AddMealComponent>;
  let element: HTMLElement;
  let navigate: ReturnType<typeof vi.spyOn>;

  function input(selector: string): HTMLInputElement {
    const found = element.querySelector<HTMLInputElement>(selector);
    if (!found) {
      throw new Error(`Brak ${selector}`);
    }
    return found;
  }

  function type(selector: string, value: string): void {
    const control = input(selector);
    control.value = value;
    control.dispatchEvent(new Event('input'));
  }

  function clickButton(text: string): void {
    Array.from(element.querySelectorAll('button'))
      .find((button) => button.textContent?.includes(text))
      ?.click();
  }

  async function parseDescription(): Promise<void> {
    parseMeal.mockReturnValue(of(ESTIMATE));
    type('#description', 'owsianka z bananem');
    clickButton('Rozpisz z AI');
    await fixture.whenStable();
  }

  beforeEach(async () => {
    parseMeal.mockReset();
    createMeal.mockReset();
    await TestBed.configureTestingModule({
      imports: [AddMealComponent],
      providers: [
        provideRouter([]),
        { provide: MealRepository, useValue: { parseMeal, createMeal } },
        { provide: ProductRepository, useValue: { search: () => of([]) } },
      ],
    }).compileComponents();
    navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(AddMealComponent);
    element = fixture.nativeElement;
    await fixture.whenStable();
  });

  afterEach(() => vi.restoreAllMocks());

  it('guesses the meal type from the time of day', () => {
    expect(mealTypeAt(new Date(2026, 10, 28, 8))).toBe('breakfast');
    expect(mealTypeAt(new Date(2026, 10, 28, 13))).toBe('lunch');
    expect(mealTypeAt(new Date(2026, 10, 28, 19))).toBe('dinner');
  });

  it('fills the ingredients and name from the AI estimate', async () => {
    await parseDescription();

    expect(parseMeal).toHaveBeenCalledWith('owsianka z bananem');
    expect(element.querySelectorAll('.item-row')).toHaveLength(2);
    expect(input('#meal-name').value).toBe('Owsianka z bananem');
    expect(element.querySelector('.macros')?.textContent).toContain('332 kcal');
  });

  it('rescales the macros when the weight is corrected', async () => {
    await parseDescription();

    type('[aria-label="Składnik 1: waga w gramach"]', '90');
    await fixture.whenStable();

    expect(input('[aria-label="Składnik 1: kalorie"]').value).toBe('337.5');
    expect(input('[aria-label="Składnik 1: białko"]').value).toBe('11.9');
    expect(element.querySelector('.macros')?.textContent).toContain('445 kcal');
  });

  it('does not lose small values while the weight is typed digit by digit', async () => {
    await parseDescription();

    for (const weight of ['1', '15', '150']) {
      type('[aria-label="Składnik 2: waga w gramach"]', weight);
    }
    await fixture.whenStable();

    expect(input('[aria-label="Składnik 2: białko"]').value).toBe('1.6');
    expect(input('[aria-label="Składnik 2: kalorie"]').value).toBe('133.8');
  });

  it('scales from a hand-corrected value', async () => {
    await parseDescription();

    type('[aria-label="Składnik 2: kalorie"]', '120');
    type('[aria-label="Składnik 2: waga w gramach"]', '60');
    await fixture.whenStable();

    expect(input('[aria-label="Składnik 2: kalorie"]').value).toBe('60');
  });

  it('explains when the AI service is down', async () => {
    parseMeal.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 502 })));
    type('#description', 'cokolwiek');
    clickButton('Rozpisz z AI');
    await fixture.whenStable();

    expect(element.querySelector('[role="alert"]')?.textContent).toContain('niedostępny');
  });

  it('does not save without ingredients', async () => {
    type('#meal-name', 'Obiad');
    clickButton('Zapisz posiłek');
    await fixture.whenStable();

    expect(createMeal).not.toHaveBeenCalled();
    expect(element.textContent).toContain('Dodaj co najmniej jeden składnik');
  });

  it('saves the meal and goes back to the dashboard', async () => {
    await parseDescription();
    createMeal.mockReturnValue(of({ id: 'm1', name: 'Owsianka z bananem' }));
    type('#eaten-at', '2026-11-28T08:15');

    clickButton('Zapisz posiłek');
    await fixture.whenStable();

    expect(createMeal).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Owsianka z bananem',
        eaten_at: new Date(2026, 10, 28, 8, 15).toISOString(),
        raw_prompt: 'owsianka z bananem',
        items: ESTIMATE.items,
      }),
    );
    expect(navigate).toHaveBeenCalledWith(['/dashboard']);
    expect(TestBed.inject(ToastService).toasts()[0]?.message).toContain('Dodano posiłek');
  });

  it('adds an ingredient by hand', async () => {
    clickButton('Dodaj składnik ręcznie');
    await fixture.whenStable();

    expect(element.querySelectorAll('.item-row')).toHaveLength(1);
  });
});
