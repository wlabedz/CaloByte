import { DatePipe, DecimalPipe, I18nPluralPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { MealRepository } from '../../core/data/meal-repository';
import { DailyTargets, MEAL_TYPE_LABELS, Meal } from '../../core/models';
import { summarizeByDay, toDayKey } from '../../core/nutrition';
import { upcomingDays } from '../../core/planning';
import { ToastService } from '../../core/toast.service';
import { MacroProgressComponent } from '../../shared/macro-progress/macro-progress.component';

@Component({
  selector: 'app-history',
  imports: [DatePipe, DecimalPipe, I18nPluralPipe, MacroProgressComponent, RouterLink],
  templateUrl: './history.component.html',
  styleUrl: './history.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HistoryComponent {
  private readonly repository = inject(MealRepository);
  private readonly toasts = inject(ToastService);

  private readonly today = new Date();
  protected readonly todayKey = toDayKey(this.today);
  protected readonly mealTypeLabels = MEAL_TYPE_LABELS;
  protected readonly mealCountLabels = { '=1': '1 posiłek', few: '# posiłki', other: '# posiłków' };
  protected readonly plannedLabels = {
    '=0': 'Nic jeszcze nie zaplanowano',
    '=1': '1 zaplanowany posiłek',
    few: '# zaplanowane posiłki',
    other: '# zaplanowanych posiłków',
  };
  protected readonly pastDaysLabels = { '=1': 'z ostatniego dnia', other: 'z ostatnich # dni' };

  protected readonly targets = signal<DailyTargets | undefined>(undefined);
  private readonly meals = signal<Meal[]>([]);
  protected readonly errorMessage = signal<string | null>(null);
  /** Posiłki ukryte do czasu, aż minie szansa na „Cofnij” (jak na Pulpicie). */
  private readonly pendingDeletion = signal<ReadonlySet<string>>(new Set());
  private readonly visibleMeals = computed(() =>
    this.meals().filter(({ id }) => !this.pendingDeletion().has(id)),
  );

  /** Dni do dzisiaj włącznie; przyszłe są w planie. */
  protected readonly days = computed(() =>
    summarizeByDay(this.visibleMeals()).filter((day) => day.date <= this.todayKey),
  );
  protected readonly plan = computed(() => upcomingDays(this.visibleMeals(), this.today));
  protected readonly plannedCount = computed(() =>
    this.plan().reduce((sum, day) => sum + day.meals.length, 0),
  );

  /** Średnia tylko z zakończonych dni — dzisiejszy, niepełny dzień zaniżałby wynik. */
  protected readonly trend = computed(() => {
    const pastDays = this.days().filter((day) => day.date < this.todayKey);
    if (pastDays.length === 0) {
      return null;
    }
    const totalKcal = pastDays.reduce((sum, day) => sum + day.totals.kcal, 0);
    return { days: pastDays.length, averageKcal: totalKcal / pastDays.length };
  });

  constructor() {
    forkJoin({ targets: this.repository.getTargets(), meals: this.repository.getMeals() })
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: ({ targets, meals }) => {
          this.targets.set(targets);
          this.meals.set(meals);
        },
        error: () =>
          this.errorMessage.set('Nie udało się wczytać historii. Spróbuj odświeżyć stronę.'),
      });
  }

  /** Posiłek znika od razu; żądanie DELETE idzie dopiero, gdy minie szansa na „Cofnij”. */
  protected deletePlanned(meal: Meal): void {
    this.errorMessage.set(null);
    this.setPendingDeletion(meal.id, true);
    this.toasts.show({
      message: `Usunięto z planu „${meal.name}”.`,
      action: { label: 'Cofnij', run: () => this.setPendingDeletion(meal.id, false) },
      onClose: (reason) => {
        if (reason !== 'action') {
          this.commitDeletion(meal);
        }
      },
    });
  }

  private commitDeletion(meal: Meal): void {
    this.repository.deleteMeal(meal.id).subscribe({
      next: () => {
        this.meals.update((meals) => meals.filter(({ id }) => id !== meal.id));
        this.setPendingDeletion(meal.id, false);
      },
      error: () => {
        this.setPendingDeletion(meal.id, false);
        this.toasts.show({
          message: `Nie udało się usunąć „${meal.name}”. Spróbuj ponownie.`,
        });
      },
    });
  }

  private setPendingDeletion(id: string, pending: boolean): void {
    this.pendingDeletion.update((ids) => {
      const next = new Set(ids);
      if (pending) {
        next.add(id);
      } else {
        next.delete(id);
      }
      return next;
    });
  }
}
