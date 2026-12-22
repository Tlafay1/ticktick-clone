// L'accueil choisi sur cet appareil, et la seule chose que la scène propose.
import { canStart } from '@/lib/method'
import type { MethodToday, SlotOccurrence, Task } from '@/types'

export type Home = 'classic' | 'mixed' | 'scene'

export const HOMES: Array<{ value: Home; label: string }> = [
  { value: 'classic', label: 'Classique : la liste du jour' },
  { value: 'mixed', label: 'Mélange : une action, puis les deux suivantes' },
  { value: 'scene', label: 'Scène : une seule action, dans un décor' },
]

const KEY = 'home'

export function readHome(): Home {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'scene' || v === 'mixed' ? v : 'classic'
  } catch { return 'classic' }
}

export function writeHome(home: Home) {
  try { localStorage.setItem(KEY, home) } catch { /* navigation privée : le choix ne tient pas */ }
}

export interface Step {
  key: string
  /** Ce qu'il y a à faire, là, tout de suite. */
  text: string
  /** La tâche derrière, quand la micro-étape a son propre texte. */
  about: string
  task: number | null
  /** Le créneau à démarrer, s'il peut l'être maintenant. */
  occurrence: number | null
}

/** Ce qu'on peut proposer, le meilleur d'abord : le créneau du moment, les suivants, puis
 * les tâches du jour par priorité. Une tâche n'y est qu'une fois, un retard ne se dit pas. */
export function stepsOf(today: MethodToday | null, tasks: Task[], now = new Date()): Step[] {
  const steps: Step[] = []
  const seen = new Set<number>()
  const pending = (today?.occurrences ?? [])
    .filter((o: SlotOccurrence) => o.status === 'planned' && o.next_action)
    .filter(o => new Date(o.end_at).getTime() > now.getTime())
    .sort((a, b) => a.start_at.localeCompare(b.start_at))
  for (const o of pending) {
    const action = o.next_action!
    if (seen.has(action.id)) continue
    seen.add(action.id)
    steps.push({
      key: `o${o.id}`, text: action.next_step || action.title, about: action.next_step ? action.title : '',
      task: action.id, occurrence: canStart(o, now) ? o.id : null,
    })
  }
  for (const t of [...tasks].filter(t => t.status === 0).sort((a, b) => b.priority - a.priority)) {
    if (seen.has(t.id)) continue
    seen.add(t.id)
    steps.push({ key: `t${t.id}`, text: t.title, about: '', task: t.id, occurrence: null })
  }
  return steps
}

export type Moment = 'dawn' | 'day' | 'dusk' | 'night'

export function momentOf(now = new Date()): Moment {
  const h = now.getHours()
  if (h < 6 || h >= 21) return 'night'
  if (h < 9) return 'dawn'
  return h < 17 ? 'day' : 'dusk'
}
