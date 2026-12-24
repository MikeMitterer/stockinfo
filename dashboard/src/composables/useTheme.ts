import { useThemeState, type ThemeState } from '@mmit/ux-foundation'

const STORAGE_KEY = 'stockinfo-theme'

/**
 * Das aktive Theme dieser App.
 *
 * Paletten, Systemvorgabe und Speichern liegen im Fundament; die App kennt nur
 * den Schlüssel, unter dem sie die Wahl ablegt. Frühere eigene Paletten
 * (`earth`, `night`, `sunset`, `neon`) haben keine Entsprechung und fallen dort
 * auf die Systemvorgabe.
 */
export function useTheme(): ThemeState {
  return useThemeState({ storageKey: STORAGE_KEY })
}
