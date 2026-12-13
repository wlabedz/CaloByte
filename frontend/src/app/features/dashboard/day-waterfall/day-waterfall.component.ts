import { formatNumber } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  LOCALE_ID,
  afterNextRender,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';

import { BalanceStep } from '../../../core/day-balance';

const HEIGHT = 210;
const MARGIN = { top: 22, bottom: 26 };
const MAX_BAR_WIDTH = 48;
/** Najmniejsza wysokość słupka, żeby mały wpis nie zniknął. */
const MIN_BAR_HEIGHT = 2;

/** Bilans dnia jako wykres kaskadowy. Każdy słupek ma podpis i wartość, więc nie ma osi ani legendy. */
@Component({
  selector: 'app-day-waterfall',
  templateUrl: './day-waterfall.component.html',
  styleUrl: './day-waterfall.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DayWaterfallComponent {
  readonly steps = input.required<BalanceStep[]>();

  private readonly locale = inject(LOCALE_ID);
  protected readonly height = HEIGHT;
  /** Szerokość mierzona z kontenera, żeby tekst w SVG nie skalował się z wykresem. */
  protected readonly width = signal(640);

  private readonly scale = computed(() => {
    const levels = this.steps().flatMap(({ from, to }) => [from, to]);
    const max = Math.max(0, ...levels);
    const min = Math.min(0, ...levels);
    const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
    return (value: number) => MARGIN.top + ((max - value) / (max - min || 1)) * plotHeight;
  });
  protected readonly zeroY = computed(() => this.scale()(0));

  protected readonly bars = computed(() => {
    const y = this.scale();
    const slot = this.width() / this.steps().length;
    const barWidth = Math.min(MAX_BAR_WIDTH, slot * 0.6);
    return this.steps().map((step, index) => {
      const top = y(Math.max(step.from, step.to));
      const cx = (index + 0.5) * slot;
      return {
        ...step,
        cx,
        x: cx - barWidth / 2,
        y: top,
        width: barWidth,
        height: Math.max(y(Math.min(step.from, step.to)) - top, MIN_BAR_HEIGHT),
        value: this.valueOf(step),
        // Łącznik prowadzi poziom po tym kroku do następnego słupka.
        connector:
          index < this.steps().length - 1
            ? { x1: cx + barWidth / 2, x2: cx + slot - barWidth / 2, y: y(step.to) }
            : null,
      };
    });
  });

  protected readonly summary = computed(
    () =>
      'Bilans dnia w kcal. ' +
      this.steps()
        .map((step) => `${step.label}: ${this.valueOf(step)}`)
        .join(', ') +
      '.',
  );

  constructor() {
    const host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      if (typeof ResizeObserver === 'undefined') {
        return;
      }
      const observer = new ResizeObserver(([entry]) => {
        const width = Math.round(entry.contentRect.width);
        if (width > 0) {
          this.width.set(width);
        }
      });
      observer.observe(host);
      destroyRef.onDestroy(() => observer.disconnect());
    });
  }

  /** Cel i wynik bez znaku, zmiany po drodze z „+” albo „−”. */
  private valueOf({ kind, from, to }: BalanceStep): string {
    const value = formatNumber(Math.abs(to - from), this.locale, '1.0-0');
    if (kind === 'target' || kind === 'left' || kind === 'over') {
      return value;
    }
    return (to > from ? '+' : '−') + value;
  }
}
