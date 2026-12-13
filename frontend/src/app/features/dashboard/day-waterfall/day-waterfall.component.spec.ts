import { registerLocaleData } from '@angular/common';
import localePl from '@angular/common/locales/pl';
import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { BalanceStep } from '../../../core/day-balance';
import { DayWaterfallComponent } from './day-waterfall.component';

registerLocaleData(localePl);

describe('DayWaterfallComponent', () => {
  const render = async (steps: BalanceStep[]) => {
    TestBed.configureTestingModule({
      imports: [DayWaterfallComponent],
      providers: [{ provide: LOCALE_ID, useValue: 'pl' }],
    });
    const fixture = TestBed.createComponent(DayWaterfallComponent);
    fixture.componentRef.setInput('steps', steps);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  };
  const edges = (element: HTMLElement, kind: string) => {
    const bar = element.querySelector(`rect.${kind}`)!;
    const top = Number(bar.getAttribute('y'));
    return { top, bottom: top + Number(bar.getAttribute('height')) };
  };

  it('hangs each bar where the previous one ended', async () => {
    const element = await render([
      { kind: 'target', label: 'Cel', from: 0, to: 1000 },
      { kind: 'activity', label: 'Aktywność', from: 1000, to: 1200 },
      { kind: 'lunch', label: 'Obiad', from: 1200, to: 500 },
      { kind: 'left', label: 'Zostało', from: 0, to: 500 },
    ]);

    expect(edges(element, 'activity').bottom).toBeCloseTo(edges(element, 'target').top);
    expect(edges(element, 'lunch').top).toBeCloseTo(edges(element, 'activity').top);
    expect(edges(element, 'left').top).toBeCloseTo(edges(element, 'lunch').bottom);
    expect(edges(element, 'left').bottom).toBeCloseTo(edges(element, 'target').bottom);
    expect(element.querySelector('svg')?.getAttribute('aria-label')?.replace(/\s/g, ' ')).toBe(
      'Bilans dnia w kcal. Cel: 1 000, Aktywność: +200, Obiad: −700, Zostało: 500.',
    );
  });

  it('draws the excess below the zero line', async () => {
    const element = await render([
      { kind: 'target', label: 'Cel', from: 0, to: 500 },
      { kind: 'lunch', label: 'Obiad', from: 500, to: -200 },
      { kind: 'over', label: 'Ponad cel', from: 0, to: -200 },
    ]);

    const zero = Number(element.querySelector('.zero')?.getAttribute('y1'));
    expect(edges(element, 'target').bottom).toBeCloseTo(zero);
    expect(edges(element, 'over').top).toBeCloseTo(zero);
    expect(edges(element, 'over').bottom).toBeGreaterThan(zero);
  });
});
