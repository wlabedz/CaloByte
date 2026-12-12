import { DatePipe, DecimalPipe, PercentPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { switchMap, tap } from 'rxjs';

import { MealRepository } from '../../core/data/meal-repository';
import { DailyTargets, Meal } from '../../core/models';
import { percentOf, toDayKey } from '../../core/nutrition';
import {
  EnergySplit,
  TARGET_TOLERANCE,
  averageTotals,
  dailySeries,
  energySplit,
  isWithinTarget,
  kcalByMealType,
  lastDaysRange,
} from '../../core/stats';
import { KcalChartComponent } from './kcal-chart/kcal-chart.component';
import { MealDonutComponent } from './meal-donut/meal-donut.component';

export const RANGE_OPTIONS = [7, 30, 90] as const;
export type RangeDays = (typeof RANGE_OPTIONS)[number];

type MacroKey = keyof EnergySplit;

const MACROS: readonly { key: MacroKey; label: string }[] = [
  { key: 'protein', label: 'Białko' },
  { key: 'fat', label: 'Tłuszcze' },
  { key: 'carbs', label: 'Węglowodany' },
];

/** Udział poniżej tego progu jest za wąski na podpis w pasku; wartość zostaje w legendzie. */
const MIN_LABELLED_SHARE = 0.08;

@Component({
  selector: 'app-stats',
  imports: [DatePipe, DecimalPipe, PercentPipe, KcalChartComponent, MealDonutComponent],
  templateUrl: './stats.component.html',
  styleUrl: './stats.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatsComponent {
  private readonly repository = inject(MealRepository);

  protected readonly rangeOptions = RANGE_OPTIONS;
  protected readonly macros = MACROS;
  protected readonly tolerancePercent = TARGET_TOLERANCE * 100;
  protected readonly todayKey = toDayKey(new Date());

  protected readonly rangeDays = signal<RangeDays>(7);
  protected readonly targets = signal<DailyTargets | undefined>(undefined);
  private readonly meals = signal<Meal[] | undefined>(undefined);
  /** Zakres, którego dotyczą wczytane posiłki; przy zmianie zakresu stare dane zostają do odpowiedzi. */
  private readonly loadedDays = signal<RangeDays>(7);
  protected readonly loading = signal(true);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly days = computed(() => {
    const meals = this.meals();
    return meals ? dailySeries(meals, lastDaysRange(this.loadedDays())) : undefined;
  });

  protected readonly loggedDays = computed(() =>
    (this.days() ?? []).filter((day) => day.mealCount > 0),
  );

  /** Bez dzisiejszego dnia, który jeszcze trwa i zaniżałby średnią (jak w Historii). */
  private readonly finishedLoggedDays = computed(() =>
    this.loggedDays().filter((day) => day.date < this.todayKey),
  );

  protected readonly average = computed(() => averageTotals(this.finishedLoggedDays()));

  protected readonly daysOnTarget = computed(() => {
    const target = this.targets()?.kcal ?? 0;
    return this.finishedLoggedDays().filter((day) => isWithinTarget(day.totals.kcal, target))
      .length;
  });

  protected readonly finishedCount = computed(() => this.finishedLoggedDays().length);

  protected readonly averagePercent = computed(() => {
    const average = this.average();
    const targets = this.targets();
    return average && targets ? percentOf(average.kcal, targets.kcal) : null;
  });

  /** Rozkład energii liczony ze wszystkich dni z wpisami: proporcje nie zależą od tego, czy dzień się skończył. */
  protected readonly splitRows = computed(() => {
    const targets = this.targets();
    const logged = averageTotals(this.loggedDays());
    const rows: { label: string; split: EnergySplit }[] = [];
    const actual = logged && energySplit(logged);
    if (actual) {
      rows.push({ label: 'Twoja średnia', split: actual });
    }
    const goal = targets && energySplit(targets);
    if (goal) {
      rows.push({ label: 'Cel', split: goal });
    }
    return rows;
  });

  protected readonly loggedAverage = computed(() => averageTotals(this.loggedDays()));

  protected readonly mealTypes = computed(() => kcalByMealType(this.meals() ?? []));

  protected readonly tableDays = computed(() => [...(this.days() ?? [])].reverse());

  constructor() {
    this.repository
      .getTargets()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (targets) => this.targets.set(targets),
        error: () => this.showError(),
      });

    toObservable(this.rangeDays)
      .pipe(
        tap(() => this.loading.set(true)),
        switchMap((days) =>
          this.repository.getMeals(lastDaysRange(days)).pipe(tap(() => this.loadedDays.set(days))),
        ),
        takeUntilDestroyed(),
      )
      .subscribe({
        next: (meals) => {
          this.meals.set(meals);
          this.loading.set(false);
        },
        error: () => this.showError(),
      });
  }

  protected setRange(days: RangeDays): void {
    this.rangeDays.set(days);
  }

  protected percentOf(value: number, target: number): number {
    return percentOf(value, target);
  }

  protected showShare(share: number): boolean {
    return share >= MIN_LABELLED_SHARE;
  }

  protected splitLabel(row: { label: string; split: EnergySplit }): string {
    const parts = MACROS.map(({ key, label }) => `${label} ${Math.round(row.split[key] * 100)}%`);
    return `${row.label}: ${parts.join(', ')}`;
  }

  private showError(): void {
    this.loading.set(false);
    this.errorMessage.set('Nie udało się wczytać statystyk. Spróbuj odświeżyć stronę.');
  }
}
