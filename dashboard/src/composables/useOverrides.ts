import { consola } from 'consola'
import { ref, type Ref } from 'vue'

import { apiClient } from '../api/client'
import { listingPath } from '../api/paths'
import { describeFailure } from '../api/reason'
import { translate } from '../i18n'
import type { OverridePatch, InstrumentSummary, OverrideField } from '../types'

/**
 * Von Hand nachgetragene Kennzahlen schreiben (T-09).
 *
 * Für Papiere, die nicht über justETF/extraETF laufen, bleiben TER,
 * Volatilität und Thesaurierung leer. Hier lassen sie sich eintragen — die
 * Vorrang-Regel wendet das Backend an: Was die Quelle liefert, gewinnt; ein
 * manueller Wert füllt nur Lücken.
 *
 * Geschickt werden nur die geänderten Felder; der Wert `null` löscht die
 * eigene Eingabe.
 */
export function useOverrides(): {
  saving: Ref<string | null>
  error: Ref<string | null>
  save: (item: InstrumentSummary, patch: OverridePatch) => Promise<void>
} {
  /** Symbol des Papiers, das gerade gespeichert wird — für die Zeilen-Anzeige. */
  const saving = ref<string | null>(null)
  const error = ref<string | null>(null)

  async function save(
    item: InstrumentSummary,
    patch: OverridePatch,
  ): Promise<void> {
    saving.value = item.symbol
    error.value = null
    try {
      await apiClient.patch(listingPath('/instruments', item.listing_id, '/details'), patch.details)
    } catch (err) {
      error.value = describeFailure(translate('errors.overrides'), err, patch.labels)
      consola.error('useOverrides.save', item.symbol, err)
    } finally {
      saving.value = null
    }
  }

  return { saving, error, save }
}

/**
 * Woher der angezeigte Wert kommt — für die Kennzeichnung in der Zeile.
 *
 * `'manual'`   Der Wert stammt aus der Eingabe; die Quelle hat keinen.
 * `'shadowed'` Es gibt eine Eingabe, aber die Quelle liefert etwas und gewinnt.
 * `null`       Nichts Manuelles im Spiel.
 */
export function overrideState(
  item: InstrumentSummary,
  field: OverrideField,
): 'manual' | 'shadowed' | null {
  if (item.manual_fields.includes(field)) return 'manual'
  if (item.shadowed_fields.includes(field)) return 'shadowed'
  return null
}

/**
 * Der von Hand gepflegte Rohwert einer Kennzahl.
 *
 * Ohne Verzweigung über die acht Felder: `manual_<field>` heißt für jedes
 * Feld exakt so wie sein Gegenstück in `InstrumentSummary`, der Zugriff ist
 * also generisch möglich statt in acht gleichförmigen Zweigen.
 */
export function manualValue<Field extends OverrideField>(
  item: InstrumentSummary,
  field: Field,
): InstrumentSummary[`manual_${Field}`] {
  return item[`manual_${field}`]
}

/**
 * Liefert die Quelle einen Wert für dieses Feld — nicht nur die Eingabe?
 *
 * Die Vorrang-Regel in einer Funktion statt an jeder Anzeige (Nacharbeit
 * Sichtprüfung, I4); heute nutzt sie `MetricValue.vue`.
 *
 * `item[field]` ist bereits der **wirksame** Wert (das Backend löst die
 * Vorrang-Regel auf); „nicht null" allein reicht deshalb nicht — im Zustand
 * `manual` ist der wirksame Wert der eingetragene, nicht der der Quelle.
 */
export function sourceProvides(item: InstrumentSummary, field: OverrideField): boolean {
  return overrideState(item, field) !== 'manual' && item[field] !== null
}
