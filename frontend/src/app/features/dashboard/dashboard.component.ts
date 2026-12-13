import { DatePipe, DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { Observable, catchError, forkJoin, of } from 'rxjs';

import { dayBalance } from '../../core/day-balance';
import { ActivityRepository } from '../../core/data/activity-repository';
import { MealRepository } from '../../core/data/meal-repository';
import {
  ACTIVITY_TYPE_LABELS,
  Activity,
  DailyTargets,
  MEAL_TYPE_LABELS,
  Meal,
} from '../../core/models';
import { sortByEatenAt, sumMacros, toDayKey } from '../../core/nutrition';
import { ToastService } from '../../core/toast.service';
import { MacroProgressComponent } from '../../shared/macro-progress/macro-progress.component';
import { ActivityFormComponent } from './activity-form/activity-form.component';
import { DayWaterfallComponent } from './day-waterfall/day-waterfall.component';

@Component({
  selector: 'app-dashboard',
  imports: [
    ActivityFormComponent,
    DatePipe,
    DayWaterfallComponent,
    DecimalPipe,
    MacroProgressComponent,
    RouterLink,
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DashboardComponent {
  private readonly repository = inject(MealRepository);
  private readonly activityRepository = inject(ActivityRepository);
  private readonly toasts = inject(ToastService);

  protected readonly today = new Date();
  protected readonly mealTypeLabels = MEAL_TYPE_LABELS;
  protected readonly activityTypeLabels = ACTIVITY_TYPE_LABELS;

  protected readonly targets = signal<DailyTargets | undefined>(undefined);
  private readonly meals = signal<Meal[]>([]);
  private readonly activities = signal<Activity[]>([]);
  protected readonly activitiesFailed = signal(false);
  protected readonly addingActivity = signal(false);
  /** Posiłki i aktywności ukryte po kliknięciu „Usuń”, ale nieusunięte, dopóki działa „Cofnij”. */
  private readonly pendingDeletion = signal<ReadonlySet<string>>(new Set());
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly todayMeals = computed(() => {
    const todayKey = toDayKey(this.today);
    const pending = this.pendingDeletion();
    return sortByEatenAt(
      this.meals().filter((meal) => !pending.has(meal.id) && toDayKey(meal.eaten_at) === todayKey),
    );
  });
  protected readonly totals = computed(() => sumMacros(this.todayMeals()));
  protected readonly todayActivities = computed(() => {
    const pending = this.pendingDeletion();
    return this.activities()
      .filter((activity) => !pending.has(activity.id))
      .sort((a, b) => Date.parse(a.performed_at) - Date.parse(b.performed_at));
  });
  protected readonly burned = computed(() =>
    this.todayActivities().reduce((sum, activity) => sum + activity.kcal, 0),
  );
  /** Ile kcal można dziś zjeść: cel z profilu powiększony o spalone na treningach. */
  protected readonly budget = computed(() => (this.targets()?.kcal ?? 0) + this.burned());
  protected readonly balanceSteps = computed(() =>
    dayBalance(this.targets()?.kcal ?? 0, this.todayActivities(), this.todayMeals()),
  );

  constructor() {
    const start = new Date(this.today.getFullYear(), this.today.getMonth(), this.today.getDate());
    const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 1);
    forkJoin({
      targets: this.repository.getTargets(),
      meals: this.repository.getMeals({ from: start, to: end }),
      // Błąd aktywności nie może zablokować posiłków.
      activities: this.activityRepository.getActivities({ from: start, to: end }).pipe(
        catchError(() => {
          this.activitiesFailed.set(true);
          return of<Activity[]>([]);
        }),
      ),
    })
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: ({ targets, meals, activities }) => {
          this.targets.set(targets);
          this.meals.set(meals);
          this.activities.set(activities);
        },
        error: () =>
          this.errorMessage.set('Nie udało się wczytać danych. Spróbuj odświeżyć stronę.'),
      });
  }

  protected addActivity(activity: Activity): void {
    this.activities.update((activities) => [...activities, activity]);
    this.addingActivity.set(false);
  }

  protected deleteMeal(meal: Meal): void {
    this.deleteWithUndo({
      id: meal.id,
      message: `Usunięto posiłek „${meal.name}”.`,
      failure: `Nie udało się usunąć posiłku „${meal.name}”. Spróbuj ponownie.`,
      request: () => this.repository.deleteMeal(meal.id),
      deleted: () => this.meals.update((meals) => meals.filter(({ id }) => id !== meal.id)),
    });
  }

  protected deleteActivity(activity: Activity): void {
    const label = ACTIVITY_TYPE_LABELS[activity.activity_type];
    this.deleteWithUndo({
      id: activity.id,
      message: `Usunięto aktywność „${label}”.`,
      failure: `Nie udało się usunąć aktywności „${label}”. Spróbuj ponownie.`,
      request: () => this.activityRepository.deleteActivity(activity.id),
      deleted: () =>
        this.activities.update((activities) => activities.filter(({ id }) => id !== activity.id)),
    });
  }

  /** Wpis znika od razu; żądanie DELETE idzie dopiero, gdy minie szansa na „Cofnij”. */
  private deleteWithUndo(entry: {
    id: string;
    message: string;
    failure: string;
    request: () => Observable<void>;
    deleted: () => void;
  }): void {
    this.errorMessage.set(null);
    this.setPendingDeletion(entry.id, true);
    this.toasts.show({
      message: entry.message,
      action: { label: 'Cofnij', run: () => this.setPendingDeletion(entry.id, false) },
      onClose: (reason) => {
        if (reason === 'action') {
          return;
        }
        entry.request().subscribe({
          next: () => {
            entry.deleted();
            this.setPendingDeletion(entry.id, false);
          },
          error: () => {
            this.setPendingDeletion(entry.id, false);
            this.errorMessage.set(entry.failure);
          },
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
