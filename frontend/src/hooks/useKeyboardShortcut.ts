import { useEffect } from 'react';

interface KeyboardShortcutOptions {
  enabled?: boolean;
  ignoreInputs?: boolean;
}

/**
 * Declarative keyboard shortcut hook supporting Escape dismissal and navigation keys
 * while cleanly avoiding conflicts inside active input fields when desired.
 */
export function useKeyboardShortcut(
  key: string,
  handler: (event: KeyboardEvent) => void,
  options: KeyboardShortcutOptions = {}
): void {
  const { enabled = true, ignoreInputs = false } = options;

  useEffect(() => {
    if (!enabled) return;

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== key) return;

      if (ignoreInputs) {
        const tag = (event.target as HTMLElement | null)?.tagName;
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
          return;
        }
      }

      handler(event);
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [key, handler, enabled, ignoreInputs]);
}
