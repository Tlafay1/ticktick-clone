// @vitest-environment happy-dom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
const today = vi.fn(), start = vi.fn(), create = vi.fn(), list = vi.fn()
vi.mock('@/api', () => ({
  methodApi: { today: () => today() },
  occurrencesApi: { start: (id: number) => start(id) },
  tasksApi: { list: () => list(), create: (d: unknown) => create(d) },
  projectsApi: { list: async () => [{ id: 9, name: 'Inbox', is_inbox: true }] },
}))
import SceneView from '@/views/SceneView.vue'
import { useProjectStore } from '@/stores/projects'

const render = async () => {
  const w = mount(SceneView, { global: { stubs: { RouterLink: true } } })
  await flushPromises()
  return w
}
const button = (w: Awaited<ReturnType<typeof render>>, text: string) => w.findAll('button').find(b => b.text() === text)

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const now = Date.now()
  today.mockResolvedValue({ occurrences: [{
    id: 7, status: 'planned', kind: 'work', start_at: new Date(now - 60_000).toISOString(),
    end_at: new Date(now + 1_500_000).toISOString(), next_action: { id: 3, title: 'Le mémoire', project: 2, next_step: 'Ouvre le plan' },
  }] })
  list.mockResolvedValue([{ id: 4, title: 'Appeler le garage', status: 0, priority: 0 }])
  start.mockResolvedValue({})
})

describe('SceneView', () => {
  it('ne montre qu\'une chose, et « Pas ça » amène l\'autre sans rien demander', async () => {
    const w = await render()
    expect(w.find('h1').text()).toBe('Ouvre le plan')
    expect(w.text()).not.toContain('Appeler le garage')
    await button(w, 'Pas ça')!.trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Appeler le garage')
  })

  it('« J\'y vais » démarre le créneau et ouvre le focus', async () => {
    const w = await render()
    await button(w, 'J\'y vais')!.trigger('click')
    await flushPromises()
    expect(start).toHaveBeenCalledWith(7)
    expect(push).toHaveBeenCalledWith('/focus')
  })

  it('le mélange laisse voir les suivantes', async () => {
    localStorage.setItem('home', 'mixed')
    expect((await render()).find('.next').text()).toContain('Appeler le garage')
  })

  it('une pensée qui ne s\'enregistre pas reste dans le champ', async () => {
    const w = await render()
    vi.spyOn(useProjectStore(), 'load').mockResolvedValue(undefined as never)
    create.mockRejectedValueOnce(new Error('réseau'))
    await w.find('input').setValue('Rappeler Paul')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect((w.find('input').element as HTMLInputElement).value).toBe('Rappeler Paul')
  })

  it('une journée illisible se dit, et ne passe pas pour une journée vide', async () => {
    list.mockRejectedValue(new Error('réseau'))
    expect((await render()).text()).toContain('n\'a pas pu se charger')
  })
})
