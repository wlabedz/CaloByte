import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';

import { ThemeService } from './core/theme.service';
import { ChatWidgetComponent } from './shared/chat-widget/chat-widget.component';
import { ToastHostComponent } from './shared/toast/toast-host.component';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, ToastHostComponent, ChatWidgetComponent],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '(document:click)': 'onDocumentClick($event)',
    '(document:keydown.escape)': 'closeMenu(true)',
  },
})
export class AppComponent {
  protected readonly navLinks = [
    { path: '/dashboard', label: 'Pulpit' },
    { path: '/history', label: 'Historia' },
    { path: '/stats', label: 'Statystyki' },
    { path: '/recipes', label: 'Przepisy' },
    { path: '/chat', label: 'Czat' },
    { path: '/profile', label: 'Profil' },
  ];

  protected readonly theme = inject(ThemeService);
  protected readonly themeToggleLabel = computed(() =>
    this.theme.theme() === 'dark' ? 'Włącz jasny motyw' : 'Włącz ciemny motyw',
  );

  /** Menu z przycisku ☰ na wąskim ekranie; na szerszym nawigacja jest zawsze widoczna (CSS). */
  protected readonly menuOpen = signal(false);
  private readonly menuButton = viewChild.required<ElementRef<HTMLButtonElement>>('menuButton');
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;

  constructor() {
    // Wybór pozycji (albo inna nawigacja) zamyka menu.
    inject(Router)
      .events.pipe(
        filter((event) => event instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.menuOpen.set(false));
  }

  protected toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  /** Escape zamyka menu i oddaje fokus przyciskowi, żeby klawiatura nie zgubiła miejsca. */
  protected closeMenu(returnFocus = false): void {
    if (!this.menuOpen()) {
      return;
    }
    this.menuOpen.set(false);
    if (returnFocus) {
      this.menuButton().nativeElement.focus();
    }
  }

  /** Klik poza nagłówkiem zamyka otwarte menu. */
  protected onDocumentClick(event: MouseEvent): void {
    const header = this.host.querySelector('.app-header');
    if (this.menuOpen() && header && !header.contains(event.target as Node)) {
      this.menuOpen.set(false);
    }
  }
}
