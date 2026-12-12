import { DecimalPipe, I18nPluralPipe, PercentPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input, signal } from '@angular/core';

import { MEAL_TYPE_LABELS, MealType } from '../../../core/models';
import { MealTypeShare } from '../../../core/stats';

const SIZE = 184;
const THICKNESS = 26;
const RADIUS = (SIZE - THICKNESS) / 2;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
/** Przerwa w kolorze tła między wycinkami, w px wzdłuż obwodu. */
const GAP = 2;

interface Slice extends MealTypeShare {
  label: string;
  dasharray: string;
  /** Przesunięcie początku wycinka; okrąg startuje od godziny 12 (obrót o -90°). */
  dashoffset: number;
}

/**
 * Wykres kołowy (donut) udziału śniadań, obiadów i kolacji w kaloriach. Środek pokazuje liczbę
 * posiłków, a po najechaniu albo fokusie na pozycji legendy — wartości tego wycinka.
 */
@Component({
  selector: 'app-meal-donut',
  imports: [DecimalPipe, I18nPluralPipe, PercentPipe],
  templateUrl: './meal-donut.component.html',
  styleUrl: './meal-donut.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MealDonutComponent {
  readonly slices = input.required<MealTypeShare[]>();

  protected readonly size = SIZE;
  protected readonly radius = RADIUS;
  protected readonly thickness = THICKNESS;
  protected readonly center = SIZE / 2;
  protected readonly mealCountLabels = { '=1': 'posiłek', few: 'posiłki', other: 'posiłków' };

  protected readonly activeType = signal<MealType | null>(null);

  protected readonly arcs = computed<Slice[]>(() => {
    const slices = this.slices();
    const gap = slices.length > 1 ? GAP : 0;
    let start = 0;
    return slices.map((slice) => {
      const length = slice.share * CIRCUMFERENCE;
      const arc: Slice = {
        ...slice,
        label: MEAL_TYPE_LABELS[slice.type],
        dasharray: `${Math.max(length - gap, 0)} ${CIRCUMFERENCE}`,
        dashoffset: -start,
      };
      start += length;
      return arc;
    });
  });

  protected readonly totalMeals = computed(() =>
    this.slices().reduce((sum, slice) => sum + slice.mealCount, 0),
  );

  protected readonly active = computed(
    () => this.arcs().find((arc) => arc.type === this.activeType()) ?? null,
  );

  protected readonly summary = computed(
    () =>
      'Wykres kołowy kalorii według posiłków: ' +
      this.arcs()
        .map((arc) => `${arc.label} ${Math.round(arc.share * 100)}%`)
        .join(', '),
  );
}
