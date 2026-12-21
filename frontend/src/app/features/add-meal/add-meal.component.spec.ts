import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import { MealRepository } from '../../core/data/meal-repository';
import { buildRecipeDetail, buildRecipeSummary } from '../../../testing/recipe-fixtures';
import { ProductRepository } from '../../core/data/product-repository';
import { RecipeRepository } from '../../core/data/recipe-repository';
import { Meal, MealEstimate } from '../../core/models';
import { toDayKey } from '../../core/nutrition';
import { ToastService } from '../../core/toast.service';
import { AddMealComponent, mealTypeAt, recipePortion } from './add-meal.component';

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

/** Przepis użytkownika na 2 porcje: składniki z wagami. */
const USER_RECIPE = buildRecipeDetail({
  id: 'r-user',
  name: 'Kurczak z ryżem',
  source: 'user',
  user_id: 'me',
  servings: 2,
  items: [
    {
      product_id: 'p1',
      product_name: 'Pierś z kurczaka',
      weight_g: 300,
      kcal: 330,
      protein: 69,
      fat: 3.6,
      carbs: 0,
      fiber: 0,
    },
    {
      product_id: 'p2',
      product_name: 'Ryż biały',
      weight_g: 150,
      kcal: 195,
      protein: 4.1,
      fat: 0.5,
      carbs: 42.3,
      fiber: 0.6,
    },
  ],
});

/** Przepis z katalogu: tylko makro na porcję, bez składników z wagami. */
const KAGGLE_RECIPE = buildRecipeDetail({ id: 'r-kaggle', name: 'Zupa dyniowa', kcal: 320 });

const recipeList = vi.fn();
const recipeGet = vi.fn();

function recipeRepositoryMock() {
  return { provide: RecipeRepository, useValue: { list: recipeList, get: recipeGet } };
}

describe('recipePortion', () => {
  it('divides a user recipe into one serving of its ingredients', () => {
    expect(recipePortion(USER_RECIPE)).toEqual([
      {
        ingredient_name: 'Pierś z kurczaka',
        weight_g: 150,
        kcal: 165,
        protein: 34.5,
        fat: 1.8,
        carbs: 0,
        fiber: 0,
      },
      {
        ingredient_name: 'Ryż biały',
        weight_g: 75,
        kcal: 97.5,
        protein: 2.1,
        fat: 0.3,
        carbs: 21.2,
        fiber: 0.3,
      },
    ]);
  });

  it('turns a catalog recipe into one serving without a weight', () => {
    expect(recipePortion(KAGGLE_RECIPE)).toEqual([
      {
        ingredient_name: 'Zupa dyniowa (1 porcja)',
        weight_g: null,
        kcal: 320,
        protein: 18.5,
        fat: 12.25,
        carbs: 35,
        fiber: 6.5,
      },
    ]);
  });
});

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
    recipeList.mockReset();
    recipeGet.mockReset();
    await TestBed.configureTestingModule({
      imports: [AddMealComponent],
      providers: [
        provideRouter([]),
        { provide: MealRepository, useValue: { parseMeal, createMeal } },
        { provide: ProductRepository, useValue: { search: () => of([]) } },
        recipeRepositoryMock(),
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

  it('adds one serving of a recipe picked from the search', async () => {
    recipeList.mockReturnValue(
      of({ items: [buildRecipeSummary({ id: 'r-user', name: 'Kurczak z ryżem' })], total: 1 }),
    );
    recipeGet.mockReturnValue(of(USER_RECIPE));

    type('[aria-label="Szukaj w przepisach"]', 'kurczak');
    await new Promise((resolve) => setTimeout(resolve, 300));
    await fixture.whenStable();
    clickButton('Kurczak z ryżem');
    await fixture.whenStable();

    expect(recipeList).toHaveBeenCalledWith({ q: 'kurczak', page: 1, limit: 8 });
    expect(recipeGet).toHaveBeenCalledWith('r-user');
    expect(element.querySelectorAll('.item-row')).toHaveLength(2);
    expect(input('[aria-label="Składnik 1: waga w gramach"]').value).toBe('150');
    expect(input('#meal-name').value).toBe('Kurczak z ryżem');
    expect(element.querySelector('.macros')?.textContent).toContain('263 kcal');
  });

  it('asks for the serving weight of a catalog recipe and keeps its macros', async () => {
    recipeList.mockReturnValue(of({ items: [buildRecipeSummary({ id: 'r-kaggle' })], total: 1 }));
    recipeGet.mockReturnValue(of(KAGGLE_RECIPE));

    type('[aria-label="Szukaj w przepisach"]', 'zupa');
    await new Promise((resolve) => setTimeout(resolve, 300));
    await fixture.whenStable();
    clickButton('Przepis r-kaggle');
    await fixture.whenStable();

    expect(element.querySelector('[role="status"]')?.textContent).toContain('wpisz wagę');
    type('[aria-label="Składnik 1: waga w gramach"]', '350');
    await fixture.whenStable();
    expect(input('[aria-label="Składnik 1: kalorie"]').value).toBe('320');
  });
});

describe('AddMealComponent opened from a recipe', () => {
  it('adds the recipe given in ?recipe=', async () => {
    recipeGet.mockReset();
    recipeGet.mockReturnValue(of(USER_RECIPE));
    await TestBed.configureTestingModule({
      imports: [AddMealComponent],
      providers: [
        provideRouter([]),
        { provide: MealRepository, useValue: {} },
        { provide: ProductRepository, useValue: { search: () => of([]) } },
        recipeRepositoryMock(),
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { paramMap: convertToParamMap({}), queryParamMap: convertToParamMap({ recipe: 'r-user' }) },
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(AddMealComponent);
    await fixture.whenStable();

    expect(recipeGet).toHaveBeenCalledWith('r-user');
    expect(fixture.nativeElement.querySelectorAll('.item-row')).toHaveLength(2);
  });
});

describe('AddMealComponent opened from the plan', () => {
  async function openWith(date: string) {
    const createMeal = vi.fn();
    const parseMeal = vi.fn(() => of(ESTIMATE));
    await TestBed.configureTestingModule({
      imports: [AddMealComponent],
      providers: [
        provideRouter([]),
        { provide: MealRepository, useValue: { createMeal, parseMeal } },
        { provide: ProductRepository, useValue: { search: () => of([]) } },
        recipeRepositoryMock(),
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { paramMap: convertToParamMap({}), queryParamMap: convertToParamMap({ date }) },
          },
        },
      ],
    }).compileComponents();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(AddMealComponent);
    await fixture.whenStable();
    return { element: fixture.nativeElement as HTMLElement, fixture, createMeal, navigate };
  }

  afterEach(() => vi.restoreAllMocks());

  it('presets the day from ?date= and saves the plan back to the history', async () => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const key = toDayKey(tomorrow);
    const { element, fixture, createMeal, navigate } = await openWith(key);

    expect(element.querySelector('h1')?.textContent).toContain('Zaplanuj posiłek');
    const eatenAt = element.querySelector<HTMLInputElement>('#eaten-at');
    expect(eatenAt?.value.startsWith(`${key}T`)).toBe(true);

    createMeal.mockReturnValue(
      of({ id: 'm1', name: 'Obiad', eaten_at: new Date(eatenAt?.value ?? '').toISOString() }),
    );
    const description = element.querySelector<HTMLTextAreaElement>('#description');
    if (description) {
      description.value = 'ryż z kurczakiem';
      description.dispatchEvent(new Event('input'));
    }
    Array.from(element.querySelectorAll('button'))
      .find((button) => button.textContent?.includes('Rozpisz z AI'))
      ?.click();
    await fixture.whenStable();
    Array.from(element.querySelectorAll('button'))
      .find((button) => button.textContent?.includes('Zapisz posiłek'))
      ?.click();
    await fixture.whenStable();

    expect(createMeal).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(['/history']);
    expect(TestBed.inject(ToastService).toasts()[0]?.message).toContain('Zaplanowano');
  });

  it('ignores an invalid ?date=', async () => {
    const { element } = await openWith('2026-02-31');

    expect(element.querySelector('h1')?.textContent).toContain('Dodaj posiłek');
  });
});

describe('AddMealComponent editing a meal', () => {
  const MEAL: Meal = {
    id: 'm1',
    user_id: 'u1',
    name: 'Owsianka',
    meal_type: 'breakfast',
    eaten_at: '2026-11-28T07:30:00.000Z',
    total_kcal: 225,
    total_protein: 7.9,
    total_fat: 3.9,
    total_carbs: 35.2,
    total_fiber: 6.1,
    raw_prompt: 'owsianka',
    items: [{ id: 'i1', meal_id: 'm1', ...ESTIMATE.items[0] }],
  };

  async function openEdit(getMeal: () => unknown, query: Record<string, string> = {}) {
    const updateMeal = vi.fn((id: string, meal: { name: string; eaten_at: string }) =>
      of({ ...MEAL, id, name: meal.name, eaten_at: meal.eaten_at }),
    );
    const createMeal = vi.fn();
    await TestBed.configureTestingModule({
      imports: [AddMealComponent],
      providers: [
        provideRouter([]),
        { provide: MealRepository, useValue: { getMeal, updateMeal, createMeal } },
        { provide: ProductRepository, useValue: { search: () => of([]) } },
        recipeRepositoryMock(),
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              paramMap: convertToParamMap({ id: 'm1' }),
              queryParamMap: convertToParamMap(query),
            },
          },
        },
      ],
    }).compileComponents();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(AddMealComponent);
    await fixture.whenStable();
    const element = fixture.nativeElement as HTMLElement;
    const saveButton = () =>
      Array.from(element.querySelectorAll<HTMLButtonElement>('button')).find((button) =>
        button.textContent?.includes('Zapisz'),
      );
    return { element, fixture, updateMeal, createMeal, navigate, saveButton };
  }

  afterEach(() => vi.restoreAllMocks());

  it('fills the form with the saved meal', async () => {
    const { element } = await openEdit(() => of(MEAL));

    expect(element.querySelector('h1')?.textContent).toContain('Edytuj posiłek');
    expect(element.querySelector<HTMLInputElement>('#meal-name')?.value).toBe('Owsianka');
    expect(element.querySelector<HTMLTextAreaElement>('#description')?.value).toBe('owsianka');
    expect(element.querySelectorAll('.item-row')).toHaveLength(1);
    expect(element.querySelector('.macros')?.textContent).toContain('225 kcal');
  });

  it('saves the changes with updateMeal and returns to the history it came from', async () => {
    const { element, fixture, updateMeal, createMeal, navigate, saveButton } = await openEdit(
      () => of(MEAL),
      { from: 'history' },
    );
    const name = element.querySelector<HTMLInputElement>('#meal-name');
    if (name) {
      name.value = 'Owsianka z jabłkiem';
      name.dispatchEvent(new Event('input'));
    }

    saveButton()?.click();
    await fixture.whenStable();

    expect(createMeal).not.toHaveBeenCalled();
    expect(updateMeal).toHaveBeenCalledWith(
      'm1',
      expect.objectContaining({ name: 'Owsianka z jabłkiem', raw_prompt: 'owsianka' }),
    );
    expect(navigate).toHaveBeenCalledWith(['/history']);
    expect(TestBed.inject(ToastService).toasts()[0]?.message).toContain('Zapisano zmiany');
  });

  it('shows an error and blocks saving when the meal is missing', async () => {
    const { element, saveButton } = await openEdit(() =>
      throwError(() => new HttpErrorResponse({ status: 404 })),
    );

    expect(element.querySelector('[role="alert"]')?.textContent).toContain('Nie znaleziono');
    expect(saveButton()?.disabled).toBe(true);
  });
});
