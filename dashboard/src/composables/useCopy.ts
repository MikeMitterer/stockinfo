import { consola } from 'consola'
import { onUnmounted, ref, type Ref } from 'vue'

import { copyText } from '../utils/clipboard'

/** Wie lange die Bestätigung stehen bleibt, in Millisekunden. */
const COPIED_MS = 1500
/** Der Hinweis beim Scheitern ist länger und verlangt eine Handlung. */
const FAILED_MS = 6000

export interface CopyOutcome {
  /** Welcher Knopf kopiert hat — bei einem einzigen Knopf ohne Bedeutung. */
  what: string
  ok: boolean
}

/** Kopiert in die Zwischenablage und meldet das Ergebnis für kurze Zeit. */
export function useCopy(): {
  outcome: Ref<CopyOutcome | null>
  copy: (text: string, what?: string) => Promise<void>
} {
  const outcome = ref<CopyOutcome | null>(null)
  let timer: ReturnType<typeof setTimeout> | undefined

  async function copy(text: string, what = ''): Promise<void> {
    const ok = await copyText(text)
    if (!ok) consola.error('useCopy.copy: Kopieren fehlgeschlagen')
    outcome.value = { what, ok }
    clearTimeout(timer)
    timer = setTimeout(() => (outcome.value = null), ok ? COPIED_MS : FAILED_MS)
  }

  onUnmounted(() => clearTimeout(timer))

  return { outcome, copy }
}
