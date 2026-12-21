import { DecimalPipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import {
  FormArray,
  FormControl,
  FormGroup,
  NonNullableFormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  EMPTY,
  Subject,
  catchError,
  debounceTime,
  distinctUntilChanged,
  filter,
  startWith,
  switchMap,
} from 'rxjs';

import { MealRepository } from '../../core/data/meal-repository';
import { ProductRepository } from '../../core/data/product-repository';
import { RecipeRepository } from '../../core/data/recipe-repository';
import {
  MEAL_TYPE_LABELS,
  Meal,
  MealEstimate,
  MealInput,
  MealItemInput,
  MealType,
  Product,
  RecipeDetail,
  RecipeSummary,
} from '../../core/models';
import { MacroTotals } from '../../core/nutrition';
import { parseDayKey } from '../../core/planning';
import { ToastService } from '../../core/toast.service';

const MACROS = ['kcal', 'protein', 'fat', 'carbs', 'fiber'] as const;
const MAX_ITEMS = 50;
const SEARCH_DEBOUNCE_MS = 250;
const MIN_QUERY_LENGTH = 2;
const RECIPE_RESULTS = 8;

type ItemGroup = FormGroup<{
  ingredient_name: FormControl<string>;
  weight_g: FormControl<number | null>;
  kcal: FormControl<number | null>;
  protein: FormControl<number | null>;
  fat: FormControl<number | null>;
  carbs: FormControl<number | null>;
  fiber: FormControl<number | null>;
}>;

/** Pora posiłku zgadywana z godziny, żeby zwykle nie trzeba było jej wybierać. */
export function mealTypeAt(date: Date): MealType {
  const hour = date.getHours();
  return hour < 11 ? 'breakfast' : hour < 16 ? 'lunch' : 'dinner';
}

/** Wartość dla `<input type="datetime-local">` w czasie lokalnym (bez strefy). */
function toLocalInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

/** Wiersz formularza: waga może być pusta, gdy trzeba ją dopiero wpisać. */
type ItemDraft = Omit<MealItemInput, 'weight_g'> & { weight_g: number | null };

/**
 * Jedna porcja przepisu jako składniki posiłku. Przepis użytkownika ma składniki z wagami,
 * więc dzielimy je przez liczbę porcji. Przepis z katalogu (Kaggle) ma tylko makro na porcję,
 * bez wag, więc staje się jednym wierszem z pustą wagą do uzupełnienia.
 */
export function recipePortion(recipe: RecipeDetail): ItemDraft[] {
  const servings = recipe.servings > 0 ? recipe.servings : 1;
  if (recipe.items.length > 0) {
    return recipe.items.map((item) => ({
      ingredient_name: item.product_name,
      weight_g: round1(item.weight_g / servings),
      kcal: round1(item.kcal / servings),
      protein: round1(item.protein / servings),
      fat: round1(item.fat / servings),
      carbs: round1(item.carbs / servings),
      fiber: round1(item.fiber / servings),
    }));
  }
  return [
    {
      ingredient_name: `${recipe.name} (1 porcja)`,
      weight_g: null,
      kcal: recipe.kcal,
      protein: recipe.protein,
      fat: recipe.fat,
      carbs: recipe.carbs,
      fiber: recipe.fiber,
    },
  ];
}

@Component({
  selector: 'app-add-meal',
  imports: [DecimalPipe, ReactiveFormsModule, RouterLink],
  templateUrl: './add-meal.component.html',
  styleUrl: './add-meal.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AddMealComponent {
  private readonly meals = inject(MealRepository);
  private readonly products = inject(ProductRepository);
  private readonly recipes = inject(RecipeRepository);
  private readonly toasts = inject(ToastService);
  private readonly router = inject(Router);
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly route = inject(ActivatedRoute);

  /** Id posiłku w trybie edycji (`/meals/:id/edit`), w trybie dodawania `null`. */
  protected readonly editingId = this.route.snapshot.paramMap.get('id');
  protected readonly loadingMeal = signal(false);
  protected readonly loadError = signal<string | null>(null);
  /** Edycję otwartą z Historii kończymy powrotem do Historii (`?from=history`). */
  private readonly fromHistory = this.route.snapshot.queryParamMap.get('from') === 'history';

  protected readonly mealTypeLabels = MEAL_TYPE_LABELS;
  protected readonly mealTypes = Object.keys(MEAL_TYPE_LABELS) as MealType[];
  protected readonly maxItems = MAX_ITEMS;
  protected readonly numberColumns = [
    { key: 'weight_g', short: 'Waga (g)', label: 'waga w gramach' },
    { key: 'kcal', short: 'kcal', label: 'kalorie' },
    { key: 'protein', short: 'B (g)', label: 'białko' },
    { key: 'fat', short: 'T (g)', label: 'tłuszcze' },
    { key: 'carbs', short: 'W (g)', label: 'węglowodany' },
    { key: 'fiber', short: 'Bł. (g)', label: 'błonnik' },
  ] as const;

  protected readonly parsing = signal(false);
  protected readonly parseError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly submitted = signal(false);
  protected readonly searchResults = signal<Product[]>([]);
  private readonly search$ = new Subject<string>();
  protected readonly recipeResults = signal<RecipeSummary[]>([]);
  protected readonly recipeMessage = signal<string | null>(null);
  protected readonly recipeError = signal<string | null>(null);
  private readonly recipeSearch$ = new Subject<string>();

  protected readonly description = new FormControl('', {
    nonNullable: true,
    validators: [Validators.maxLength(2000)],
  });

  protected readonly items = new FormArray<ItemGroup>([]);

  private readonly now = new Date();
  /** Widok otwarty z planu w Historii (data w przyszłości). */
  protected readonly planning = signal(false);
  protected readonly backLink = computed(() =>
    this.planning() || this.fromHistory ? '/history' : '/dashboard',
  );
  protected readonly form = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(200)]],
    meal_type: [mealTypeAt(this.now), Validators.required],
    eaten_at: [toLocalInput(this.now), Validators.required],
    items: this.items,
  });

  private readonly itemsValue = toSignal(this.items.valueChanges.pipe(startWith(null)));

  protected readonly totals = computed<MacroTotals>(() => {
    this.itemsValue();
    const totals: MacroTotals = { kcal: 0, protein: 0, fat: 0, carbs: 0, fiber: 0 };
    for (const group of this.items.controls) {
      for (const key of MACROS) {
        totals[key] += Number(group.controls[key].value) || 0;
      }
    }
    return totals;
  });

  constructor() {
    this.search$
      .pipe(
        debounceTime(SEARCH_DEBOUNCE_MS),
        distinctUntilChanged(),
        filter((query) => query.length >= MIN_QUERY_LENGTH),
        switchMap((query) =>
          this.products.search(query).pipe(
            catchError(() => {
              this.searchResults.set([]);
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((results) => this.searchResults.set(results));

    this.recipeSearch$
      .pipe(
        debounceTime(SEARCH_DEBOUNCE_MS),
        distinctUntilChanged(),
        filter((query) => query.length >= MIN_QUERY_LENGTH),
        switchMap((query) =>
          this.recipes.list({ q: query, page: 1, limit: RECIPE_RESULTS }).pipe(
            catchError(() => {
              this.recipeResults.set([]);
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((page) => this.recipeResults.set(page.items));

    if (this.editingId) {
      this.loadMeal(this.editingId);
      return;
    }
    const query = this.route.snapshot.queryParamMap;
    // „Dodaj do dziennika” na stronie przepisu otwiera ten widok z ?recipe=<id>.
    const recipeId = query.get('recipe');
    if (recipeId) {
      this.loadRecipe(recipeId);
    }
    // „Zaplanuj” w Historii otwiera ten widok z ?date=YYYY-MM-DD: ta data, obecna godzina.
    const plannedDay = parseDayKey(query.get('date'));
    if (plannedDay) {
      plannedDay.setHours(this.now.getHours(), this.now.getMinutes());
      this.form.controls.eaten_at.setValue(toLocalInput(plannedDay));
      this.planning.set(plannedDay > this.now);
    }
  }

  private loadMeal(id: string): void {
    this.loadingMeal.set(true);
    this.meals.getMeal(id).subscribe({
      next: (meal) => {
        this.loadingMeal.set(false);
        this.applyMeal(meal);
      },
      error: (error: HttpErrorResponse) => {
        this.loadingMeal.set(false);
        this.loadError.set(
          error.status === 404
            ? 'Nie znaleziono tego posiłku. Mógł zostać usunięty.'
            : 'Nie udało się wczytać posiłku. Spróbuj ponownie.',
        );
      },
    });
  }

  private applyMeal(meal: Meal): void {
    const eatenAt = new Date(meal.eaten_at);
    this.form.patchValue({
      name: meal.name,
      meal_type: meal.meal_type,
      eaten_at: toLocalInput(eatenAt),
    });
    this.description.setValue(meal.raw_prompt ?? '');
    this.items.clear();
    for (const item of meal.items) {
      this.addItem(item);
    }
    this.planning.set(eatenAt > this.now);
  }

  /** Wysyła opis do LLM i zastępuje listę składników jego szacunkiem. */
  protected parse(): void {
    const description = this.description.value.trim();
    if (!description) {
      this.parseError.set('Opisz najpierw, co zjadłeś, np. „owsianka z bananem”.');
      return;
    }
    this.parsing.set(true);
    this.parseError.set(null);
    this.meals.parseMeal(description).subscribe({
      next: (estimate) => this.applyEstimate(estimate),
      error: (error: HttpErrorResponse) => {
        this.parsing.set(false);
        this.parseError.set(
          error.status === 502
            ? 'Asystent AI jest teraz niedostępny. Spróbuj za chwilę albo dodaj składniki ręcznie.'
            : 'Nie udało się rozpisać posiłku. Spróbuj ponownie.',
        );
      },
    });
  }

  private applyEstimate(estimate: MealEstimate): void {
    this.parsing.set(false);
    if (estimate.items.length === 0) {
      this.parseError.set('Nie rozpoznano w opisie żadnych produktów. Spróbuj opisać to inaczej.');
      return;
    }
    this.items.clear();
    for (const item of estimate.items.slice(0, MAX_ITEMS)) {
      this.addItem(item);
    }
    if (!this.form.controls.name.value.trim()) {
      this.form.controls.name.setValue(estimate.name);
    }
  }

  protected addEmptyItem(): void {
    this.addItem();
  }

  protected onSearch(event: Event): void {
    const query = (event.target as HTMLInputElement).value.trim();
    if (query.length < MIN_QUERY_LENGTH) {
      this.searchResults.set([]);
    }
    this.search$.next(query);
  }

  /** Produkt z katalogu: 100 g, więc makra to wprost wartości na 100 g. */
  protected pick(product: Product, input: HTMLInputElement): void {
    this.addItem({
      ingredient_name: product.name,
      weight_g: 100,
      kcal: product.kcal,
      protein: product.protein,
      fat: product.fat,
      carbs: product.carbs,
      fiber: product.fiber,
    });
    input.value = '';
    this.searchResults.set([]);
  }

  protected onRecipeSearch(event: Event): void {
    const query = (event.target as HTMLInputElement).value.trim();
    if (query.length < MIN_QUERY_LENGTH) {
      this.recipeResults.set([]);
    }
    this.recipeSearch$.next(query);
  }

  protected pickRecipe(recipe: RecipeSummary, input: HTMLInputElement): void {
    input.value = '';
    this.recipeResults.set([]);
    this.loadRecipe(recipe.id);
  }

  /** Dokłada do posiłku jedną porcję przepisu (lista z wyszukiwarki nie ma składników). */
  private loadRecipe(id: string): void {
    this.recipeError.set(null);
    this.recipes.get(id).subscribe({
      next: (recipe) => this.applyRecipe(recipe),
      error: () => this.recipeError.set('Nie udało się wczytać przepisu. Spróbuj ponownie.'),
    });
  }

  private applyRecipe(recipe: RecipeDetail): void {
    const rows = recipePortion(recipe);
    for (const row of rows.slice(0, Math.max(0, MAX_ITEMS - this.items.length))) {
      this.addItem(row);
    }
    if (!this.form.controls.name.value.trim()) {
      this.form.controls.name.setValue(recipe.name);
    }
    this.recipeMessage.set(
      recipe.items.length > 0
        ? `Dodano 1 porcję przepisu „${recipe.name}”. Więcej niż porcja? Popraw gramatury.`
        : `Dodano 1 porcję przepisu „${recipe.name}”. Przepis z katalogu nie ma wag składników, ` +
            'więc wpisz wagę swojej porcji.',
    );
  }

  protected removeItem(index: number): void {
    this.items.removeAt(index);
  }

  protected rowInvalid(group: ItemGroup): boolean {
    return group.invalid && (group.touched || this.submitted());
  }

  protected invalid(field: 'name' | 'eaten_at'): boolean {
    const control = this.form.controls[field];
    return control.invalid && (control.touched || this.submitted());
  }

  protected submit(): void {
    this.submitted.set(true);
    this.saveError.set(null);
    if (
      this.loadingMeal() ||
      this.loadError() ||
      this.form.invalid ||
      this.items.length === 0 ||
      this.items.length > MAX_ITEMS
    ) {
      this.form.markAllAsTouched();
      return;
    }
    const value = this.form.getRawValue();
    const meal: MealInput = {
      name: value.name.trim(),
      meal_type: value.meal_type,
      eaten_at: new Date(value.eaten_at).toISOString(),
      raw_prompt: this.description.value.trim() || null,
      items: this.items.getRawValue().map((item): MealItemInput => ({
        ingredient_name: item.ingredient_name.trim(),
        weight_g: Number(item.weight_g),
        kcal: Number(item.kcal),
        protein: Number(item.protein),
        fat: Number(item.fat),
        carbs: Number(item.carbs),
        fiber: Number(item.fiber),
      })),
    };
    this.saving.set(true);
    const request = this.editingId
      ? this.meals.updateMeal(this.editingId, meal)
      : this.meals.createMeal(meal);
    request.subscribe({
      next: (saved) => {
        this.saving.set(false);
        // Posiłek z przyszłą datą to plan: wracamy do Historii, gdzie jest widoczny.
        const planned = Date.parse(saved.eaten_at) > Date.now();
        this.toasts.show({
          message: this.editingId
            ? `Zapisano zmiany w posiłku „${saved.name}”.`
            : planned
              ? `Zaplanowano posiłek „${saved.name}”.`
              : `Dodano posiłek „${saved.name}”.`,
        });
        void this.router.navigate([planned || this.fromHistory ? '/history' : '/dashboard']);
      },
      error: () => {
        this.saving.set(false);
        this.saveError.set('Nie udało się zapisać posiłku. Spróbuj ponownie.');
      },
    });
  }

  private addItem(item?: ItemDraft): void {
    const macro = (value: number | undefined) =>
      this.fb.control<number | null>(value ?? null, [
        Validators.required,
        Validators.min(0),
        Validators.max(99999),
      ]);
    const group: ItemGroup = this.fb.group({
      ingredient_name: [
        item?.ingredient_name ?? '',
        [Validators.required, Validators.maxLength(200)],
      ],
      weight_g: this.fb.control<number | null>(item?.weight_g ?? null, [
        Validators.required,
        Validators.min(0.1),
        Validators.max(99999),
      ]),
      kcal: macro(item?.kcal),
      protein: macro(item?.protein),
      fat: macro(item?.fat),
      carbs: macro(item?.carbs),
      fiber: macro(item?.fiber),
    });
    // Poprawka gramatury przelicza makra proporcjonalnie (np. 60 g → 90 g to ×1,5). Liczymy
    // od wartości „na gram” bez zaokrągleń, bo przy wpisywaniu „150” waga przechodzi przez
    // 1 g i 15 g, a zaokrąglanie po drodze gubiłoby małe wartości.
    const perGram: Partial<Record<(typeof MACROS)[number], number>> = {};
    const rememberPerGram = (key: (typeof MACROS)[number]) => {
      const weight = group.controls.weight_g.value;
      const value = group.controls[key].value;
      if (weight && weight > 0 && value !== null) {
        perGram[key] = value / weight;
      } else {
        delete perGram[key];
      }
    };
    for (const key of MACROS) {
      rememberPerGram(key);
      // Ręczna zmiana wartości staje się nową bazą do przeliczeń.
      group.controls[key].valueChanges.subscribe(() => rememberPerGram(key));
    }
    group.controls.weight_g.valueChanges.subscribe((weight) => {
      if (!weight || weight <= 0) {
        return;
      }
      for (const key of MACROS) {
        const base = perGram[key];
        if (base !== undefined) {
          group.controls[key].setValue(round1(base * weight), { emitEvent: false });
        }
      }
      // setValue bez zdarzeń nie odświeża sum, więc szturchamy całą grupę.
      group.updateValueAndValidity();
    });
    this.items.push(group);
  }
}
