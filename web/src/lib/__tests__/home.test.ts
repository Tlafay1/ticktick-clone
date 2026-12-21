// @vitest-environment happy-dom
import { beforeEach, describe, expect, it } from 'vitest'
import { momentOf, readHome, stepsOf, writeHome } from '@/lib/home'
import type { MethodToday, SlotOccurrence, Task } from '@/types'

const NOW = new Date(2026, 11, 22, 10, 0)
const at = (h: number, m = 0) => new Date(2026, 11, 22, h, m).toISOString()
const occ = (id: number, h: number, over: Partial<SlotOccurrence> = {}) => ({
  id, status: 'planned', kind: 'work', start_at: at(h), end_at: at(h, 50),
  next_action: { id: id * 10, title: `Tâche ${id}`, project: 1 }, ...over,
}) as SlotOccurrence
const day = (...occurrences: SlotOccurrence[]) => ({ occurrences }) as unknown as MethodToday
const task = (id: number, priority = 0, status = 0) => ({ id, title: `T${id}`, priority, status }) as Task

describe('stepsOf', () => {
  it('propose le créneau du moment avant les suivants, puis les tâches par priorité', () => {
    const steps = stepsOf(day(occ(2, 15), occ(1, 10)), [task(1), task(2, 5)], NOW)
    expect(steps.map(s => s.key)).toEqual(['o1', 'o2', 't2', 't1'])
    // 15 h est trop loin pour démarrer : on y va sans ouvrir ce créneau.
    expect(steps.map(s => s.occurrence)).toEqual([1, null, null, null])
  })

  it('montre la micro-étape, et la tâche derrière', () => {
    const [step] = stepsOf(day(occ(1, 10, {
      next_action: { id: 5, title: 'Le mémoire', project: 1, next_step: 'Ouvre le plan' },
    })), [task(5)], NOW)
    expect([step.text, step.about]).toEqual(['Ouvre le plan', 'Le mémoire'])
  })

  it('ne répète pas une tâche, et oublie ce qui est fini ou passé', () => {
    const steps = stepsOf(day(occ(1, 10), occ(3, 8), occ(4, 11, { status: 'honored' })), [task(10), task(7, 0, 2)], NOW)
    expect(steps.map(s => s.key)).toEqual(['o1'])
  })

  it('sans méthode, les tâches suffisent', () => {
    expect(stepsOf(null, [task(1)], NOW)).toHaveLength(1)
  })
})

describe('le choix de l\'accueil', () => {
  beforeEach(() => localStorage.clear())
  it('reste classique tant que rien n\'est choisi, ou si la valeur est inconnue', () => {
    expect(readHome()).toBe('classic')
    localStorage.setItem('home', 'autre')
    expect(readHome()).toBe('classic')
    writeHome('scene')
    expect(readHome()).toBe('scene')
  })
})

it('le décor suit l\'heure', () => {
  expect([3, 7, 12, 19, 23].map(h => momentOf(new Date(2026, 0, 1, h)))).toEqual(['night', 'dawn', 'day', 'dusk', 'night'])
})
