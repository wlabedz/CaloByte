import { isChunkLoadError, ReloadTarget, reloadOnStaleChunk } from './stale-chunk';

describe('stale chunk reload', () => {
  function fakeTarget(stored: string | null = null) {
    const store = new Map<string, string>();
    if (stored !== null) store.set('calobyte.chunk-reload-at', stored);
    const calls: string[] = [];
    const target: ReloadTarget = {
      sessionStorage: {
        getItem: (key) => store.get(key) ?? null,
        setItem: (key, value) => void store.set(key, value),
      },
      history: { replaceState: (_data, _unused, url) => void calls.push(`replace ${String(url)}`) },
      location: { reload: () => void calls.push('reload') },
    };
    return { target, calls, store };
  }

  const chunkError = new TypeError(
    'Failed to fetch dynamically imported module: https://example.test/chunk-ABC.js',
  );

  it('recognises chunk load errors from Chrome, Safari and Firefox', () => {
    expect(isChunkLoadError(chunkError)).toBe(true);
    expect(isChunkLoadError(new TypeError('Importing a module script failed.'))).toBe(true);
    expect(isChunkLoadError(new TypeError('error loading dynamically imported module'))).toBe(true);
    expect(isChunkLoadError(new Error('Something else'))).toBe(false);
  });

  it('reloads straight into the target page', () => {
    const { target, calls } = fakeTarget();
    expect(reloadOnStaleChunk({ url: '/add-meal', error: chunkError }, target, 50_000)).toBe(true);
    expect(calls).toEqual(['replace #/add-meal', 'reload']);
  });

  it('ignores other navigation errors', () => {
    const { target, calls } = fakeTarget();
    expect(reloadOnStaleChunk({ url: '/x', error: new Error('boom') }, target)).toBe(false);
    expect(calls).toEqual([]);
  });

  it('does not loop when the chunk is still missing after a reload', () => {
    const { target, calls } = fakeTarget('45000');
    expect(reloadOnStaleChunk({ url: '/add-meal', error: chunkError }, target, 50_000)).toBe(false);
    expect(calls).toEqual([]);
  });

  it('reloads again once the cooldown has passed', () => {
    const { target, calls } = fakeTarget('1000');
    expect(reloadOnStaleChunk({ url: '/stats', error: chunkError }, target, 50_000)).toBe(true);
    expect(calls).toEqual(['replace #/stats', 'reload']);
  });
});
