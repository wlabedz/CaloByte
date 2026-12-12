import { NavigationError } from '@angular/router';

/**
 * Po deployu GitHub Pages ma tylko nowe pliki z nowymi hashami. Karta
 * otwarta wcześniej dalej używa starego main.js, więc pobranie leniwej
 * trasy kończy się 404 i router po cichu anuluje nawigację. Wtedy
 * przeładowujemy stronę od razu na docelowy adres, żeby pobrać nową wersję.
 */

const RELOAD_KEY = 'calobyte.chunk-reload-at';
/** Drugi błąd w tym oknie to nie stara karta, tylko prawdziwa awaria: nie zapętlamy przeładowań. */
const RELOAD_COOLDOWN_MS = 10_000;

const CHUNK_ERROR =
  /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|ChunkLoadError/i;

export function isChunkLoadError(error: unknown): boolean {
  const text = error instanceof Error ? `${error.name}: ${error.message}` : String(error);
  return CHUNK_ERROR.test(text);
}

export interface ReloadTarget {
  readonly sessionStorage: Pick<Storage, 'getItem' | 'setItem'>;
  readonly history: Pick<History, 'replaceState'>;
  readonly location: Pick<Location, 'reload'>;
}

/** Zwraca true, gdy zlecono przeładowanie. */
export function reloadOnStaleChunk(
  navigation: Pick<NavigationError, 'url' | 'error'>,
  target: ReloadTarget = window,
  now = Date.now(),
): boolean {
  if (!isChunkLoadError(navigation.error)) return false;

  const last = Number(target.sessionStorage.getItem(RELOAD_KEY));
  if (Number.isFinite(last) && now - last < RELOAD_COOLDOWN_MS) return false;

  target.sessionStorage.setItem(RELOAD_KEY, String(now));
  // Hash location: po przeładowaniu router otworzy od razu docelową stronę.
  target.history.replaceState(null, '', `#${navigation.url}`);
  target.location.reload();
  return true;
}
