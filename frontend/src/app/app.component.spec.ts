import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { AppComponent } from './app.component';
import { appConfig } from './app.config';

describe('AppComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent],
      providers: appConfig.providers,
    }).compileComponents();
  });

  afterEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
  });

  it('links to the main views with hash URLs (GitHub Pages)', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();

    const element: HTMLElement = fixture.nativeElement;
    const hrefs = Array.from(element.querySelectorAll('nav a'), (link) =>
      link.getAttribute('href'),
    );
    expect(hrefs).toEqual([
      '#/dashboard',
      '#/history',
      '#/stats',
      '#/recipes',
      '#/chat',
      '#/profile',
    ]);
  });

  it('switches the theme from the header', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();
    const toggle = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.theme-toggle',
    );

    toggle?.click();
    await fixture.whenStable();

    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    expect(toggle?.getAttribute('aria-label')).toBe('Włącz jasny motyw');
  });

  it('redirects unknown paths to the dashboard', async () => {
    localStorage.setItem(
      'calobyte.activeUser',
      JSON.stringify({ id: 'u1', name: 'Anna Nowak', token: 'tok-1' }),
    );
    await RouterTestingHarness.create('/nie-ma-takiej-strony');

    expect(TestBed.inject(Router).url).toBe('/dashboard');
  });

  it('sends a logged-out user to the login page', async () => {
    await RouterTestingHarness.create('/recipes');

    expect(TestBed.inject(Router).url).toBe('/profile');
  });

  it('opens the menu from the burger button and closes it on navigation and Escape', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    const element: HTMLElement = fixture.nativeElement;
    // W dokumencie, żeby dało się sprawdzić, gdzie trafia fokus.
    document.body.appendChild(element);
    await fixture.whenStable();
    const button = element.querySelector<HTMLButtonElement>('.menu-toggle')!;
    // jsdom nie liczy media queries, więc przycisk ☰ jest ukryty jak na szerokim ekranie.
    button.style.display = 'grid';
    const nav = element.querySelector('nav')!;

    expect(button.getAttribute('aria-controls')).toBe(nav.id);
    expect(button.getAttribute('aria-expanded')).toBe('false');

    button.click();
    await fixture.whenStable();
    expect(button.getAttribute('aria-expanded')).toBe('true');
    expect(nav.classList).toContain('open');
    expect(button.getAttribute('aria-label')).toBe('Zamknij menu');

    await TestBed.inject(Router).navigateByUrl('/profile');
    await fixture.whenStable();
    expect(button.getAttribute('aria-expanded')).toBe('false');

    button.click();
    await fixture.whenStable();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await fixture.whenStable();
    expect(button.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(button);
    element.remove();
  });

  it('closes the menu on a click outside the header', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await fixture.whenStable();
    const element: HTMLElement = fixture.nativeElement;
    const button = element.querySelector<HTMLButtonElement>('.menu-toggle')!;

    button.click();
    await fixture.whenStable();
    document.body.click();
    await fixture.whenStable();

    expect(button.getAttribute('aria-expanded')).toBe('false');
  });
});
