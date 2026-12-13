import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ActivityRepository } from '../../../core/data/activity-repository';
import { ACTIVITY_TYPE_LABELS, Activity, ActivityRate, ActivityType } from '../../../core/models';

/** Dodanie dzisiejszej aktywności. Podpowiada kcal z czasu, dopóki użytkownik nie wpisze własnych. */
@Component({
  selector: 'app-activity-form',
  imports: [ReactiveFormsModule],
  templateUrl: './activity-form.component.html',
  styleUrl: './activity-form.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ActivityFormComponent {
  private readonly repository = inject(ActivityRepository);
  private readonly fb = inject(NonNullableFormBuilder);
  private rates: ActivityRate[] = [];

  readonly created = output<Activity>();
  readonly closed = output<void>();

  protected readonly typeLabels = ACTIVITY_TYPE_LABELS;
  protected readonly typeOptions = Object.keys(ACTIVITY_TYPE_LABELS) as ActivityType[];
  protected readonly saving = signal(false);
  protected readonly submitted = signal(false);
  protected readonly errorMessage = signal<string | null>(null);

  protected readonly form = this.fb.group({
    activity_type: ['running' as ActivityType],
    duration_min: [
      30 as number | null,
      [Validators.required, Validators.min(1), Validators.max(1440), Validators.pattern(/^\d+$/)],
    ],
    kcal: [null as number | null, [Validators.required, Validators.min(1), Validators.max(10000)]],
  });

  constructor() {
    const { activity_type, duration_min } = this.form.controls;
    activity_type.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => this.suggestKcal());
    duration_min.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => this.suggestKcal());
    this.repository
      .getRates()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (rates) => {
          this.rates = rates;
          this.suggestKcal();
        },
        // Bez podpowiedzi formularz nadal działa: kcal można wpisać ręcznie.
        error: () => undefined,
      });
  }

  private suggestKcal(): void {
    const { activity_type, duration_min, kcal } = this.form.controls;
    const rate = this.rates.find((r) => r.activity_type === activity_type.value);
    if (kcal.dirty || !rate) {
      return;
    }
    const minutes = duration_min.valid ? duration_min.value : null;
    kcal.setValue(minutes === null ? null : Math.max(1, Math.round(rate.kcal_per_min * minutes)));
  }

  protected isInvalid(name: 'duration_min' | 'kcal'): boolean {
    const control = this.form.controls[name];
    return control.invalid && (control.touched || this.submitted());
  }

  protected submit(): void {
    if (this.saving()) {
      return;
    }
    this.submitted.set(true);
    this.errorMessage.set(null);
    if (this.form.invalid) {
      return;
    }
    const value = this.form.getRawValue();
    this.saving.set(true);
    this.repository
      .createActivity({
        activity_type: value.activity_type,
        duration_min: value.duration_min!,
        kcal: value.kcal!,
        performed_at: new Date().toISOString(),
      })
      .subscribe({
        next: (activity) => {
          this.saving.set(false);
          this.created.emit(activity);
        },
        error: (error: unknown) => {
          this.saving.set(false);
          const detail = error instanceof HttpErrorResponse ? error.error?.detail : undefined;
          this.errorMessage.set(
            typeof detail === 'string'
              ? detail
              : 'Nie udało się zapisać aktywności. Spróbuj ponownie.',
          );
        },
      });
  }
}
