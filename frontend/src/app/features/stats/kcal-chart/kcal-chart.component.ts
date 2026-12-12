import { DatePipe, DecimalPipe, I18nPluralPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';

import { percentOf } from '../../../core/nutrition';
import { DayStat, niceTicks } from '../../../core/stats';

const HEIGHT = 240;
const MARGIN = { top: 20, right: 12, bottom: 28, left: 48 };
const MAX_BAR_WIDTH = 24;
const CORNER = 4;

interface Bar {
  day: DayStat;
  /** Środek slotu dnia. */
  cx: number;
  slotX: number;
  path: string | null;
}

/** Słupek z zaokrąglonym końcem (4 px) i prostą podstawą na osi. */
function barPath(x: number, width: number, top: number, baseline: number): string {
  const r = Math.min(CORNER, width / 2, baseline - top);
  return [
    `M${x},${baseline}`,
    `V${top + r}`,
    `A${r},${r} 0 0 1 ${x + r},${top}`,
    `H${x + width - r}`,
    `A${r},${r} 0 0 1 ${x + width},${top + r}`,
    `V${baseline}`,
    'Z',
  ].join(' ');
}

/**
 * Kalorie dzień po dniu z linią celu. Tooltip pokazuje się po najechaniu na dzień albo po
 * przejściu strzałkami, gdy wykres ma fokus; te same liczby są w tabeli pod wykresem.
 */
@Component({
  selector: 'app-kcal-chart',
  imports: [DatePipe, DecimalPipe, I18nPluralPipe],
  templateUrl: './kcal-chart.component.html',
  styleUrl: './kcal-chart.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class KcalChartComponent {
  readonly days = input.required<DayStat[]>();
  readonly target = input.required<number>();

  protected readonly height = HEIGHT;
  protected readonly margin = MARGIN;
  protected readonly mealCountLabels = { '=1': '1 posiłek', few: '# posiłki', other: '# posiłków' };

  /** Szerokość mierzona z kontenera, żeby tekst w SVG nie skalował się z wykresem. */
  protected readonly width = signal(640);
  protected readonly activeIndex = signal<number | null>(null);

  private readonly plotWidth = computed(() =>
    Math.max(this.width() - MARGIN.left - MARGIN.right, 1),
  );
  protected readonly baseline = HEIGHT - MARGIN.bottom;

  protected readonly ticks = computed(() => {
    const maxKcal = Math.max(0, ...this.days().map((day) => day.totals.kcal));
    return niceTicks(Math.max(maxKcal, this.target()) * 1.05);
  });

  private readonly yMax = computed(() => this.ticks().at(-1) || 1);

  protected y(value: number): number {
    const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
    return this.baseline - (value / this.yMax()) * plotHeight;
  }

  protected readonly slotWidth = computed(() => this.plotWidth() / Math.max(this.days().length, 1));

  protected readonly bars = computed<Bar[]>(() => {
    const slot = this.slotWidth();
    // Co najmniej 2 px przerwy między słupkami, nawet przy 90 dniach na wąskim ekranie.
    const barWidth = Math.max(Math.min(MAX_BAR_WIDTH, slot * 0.7, slot - 2), 1);
    return this.days().map((day, index) => {
      const slotX = MARGIN.left + index * slot;
      const cx = slotX + slot / 2;
      const top = this.y(day.totals.kcal);
      const path =
        day.totals.kcal > 0 ? barPath(cx - barWidth / 2, barWidth, top, this.baseline) : null;
      return { day, cx, slotX, path };
    });
  });

  /** Podpisy osi X liczone od dzisiaj wstecz, żeby ostatni dzień zawsze miał etykietę. */
  protected readonly xLabels = computed(() => {
    const bars = this.bars();
    const count = bars.length;
    const minGap = count <= 7 ? 1 : 56;
    const every = Math.max(1, Math.ceil(minGap / this.slotWidth()));
    return bars.filter((_, index) => (count - 1 - index) % every === 0);
  });

  protected readonly shortLabels = computed(() => this.days().length <= 7);

  protected readonly targetY = computed(() => this.y(this.target()));
  protected readonly plotRight = computed(() => this.width() - MARGIN.right);

  protected readonly active = computed(() => {
    const index = this.activeIndex();
    const bar = index === null ? undefined : this.bars()[index];
    if (!bar) {
      return null;
    }
    // Tooltip po tej stronie słupka, po której jest więcej miejsca, żeby go nie zasłaniał.
    const onLeft = bar.cx > this.width() / 2;
    return {
      bar,
      percent: percentOf(bar.day.totals.kcal, this.target()),
      left: onLeft ? null : bar.cx + 12,
      right: onLeft ? this.width() - bar.cx + 12 : null,
    };
  });

  protected readonly summary = computed(
    () =>
      `Wykres słupkowy kalorii z ostatnich ${this.days().length} dni, cel ${Math.round(this.target())} kcal. ` +
      'Strzałki w lewo i w prawo przechodzą między dniami. Wszystkie wartości są też w tabeli pod wykresem.',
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

  protected onKeydown(event: KeyboardEvent): void {
    const last = this.days().length - 1;
    const current = this.activeIndex() ?? last;
    const next: Record<string, number> = {
      ArrowLeft: Math.max(current - 1, 0),
      ArrowRight: Math.min(current + 1, last),
      Home: 0,
      End: last,
    };
    if (event.key in next) {
      event.preventDefault();
      this.activeIndex.set(next[event.key]);
    } else if (event.key === 'Escape') {
      this.activeIndex.set(null);
    }
  }

  protected onFocus(): void {
    if (this.activeIndex() === null) {
      this.activeIndex.set(this.days().length - 1);
    }
  }
}
