<script setup lang="ts">
// L'accueil « une seule chose à faire » : pas de menu, pas de compteur, pas de retard.
// « Pas ça » amène la suivante sans rien demander. Le classeur reste à un geste.
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { methodApi, occurrencesApi, tasksApi } from '@/api'
import { pushToast } from '@/composables/useToast'
import { momentOf, readHome, stepsOf, type Moment, type Step } from '@/lib/home'
import { useProjectStore } from '@/stores/projects'
import { useTaskStore } from '@/stores/tasks'

const router = useRouter()
const taskStore = useTaskStore()
const projectStore = useProjectStore()
const mixed = readHome() === 'mixed'
const steps = ref<Step[]>([])
const index = ref(0)
const loaded = ref(false)
const failed = ref(false)
const busy = ref(false)
const thought = ref('')
const moment = ref<Moment>(momentOf())

async function load() {
  try {
    const [today] = await Promise.all([methodApi.today().catch(() => null), taskStore.loadSmartList('today')])
    steps.value = stepsOf(today, taskStore.tasks)
    failed.value = false
  } catch {
    failed.value = true
  }
  index.value = 0
  loaded.value = true
}

// Revenir sur l'app une heure plus tard ne doit pas montrer l'heure d'avant.
function refresh() {
  if (document.visibilityState !== 'visible') return
  moment.value = momentOf()
  load()
}
onMounted(() => { load(); document.addEventListener('visibilitychange', refresh) })
onUnmounted(() => document.removeEventListener('visibilitychange', refresh))

const step = computed(() => steps.value[index.value] ?? null)
const next = computed(() =>
  steps.value.length < 2 ? [] : [1, 2].slice(0, steps.value.length - 1)
    .map(n => steps.value[(index.value + n) % steps.value.length]))

function another() {
  index.value = (index.value + 1) % steps.value.length
}

async function go() {
  if (busy.value || !step.value) return
  busy.value = true
  try {
    if (step.value.occurrence) await occurrencesApi.start(step.value.occurrence)
    router.push('/focus')
  } catch {
    pushToast('Le créneau n\'a pas démarré. Réessaie dans un instant.', 'error')
  } finally {
    busy.value = false
  }
}

async function keep() {
  const title = thought.value.trim()
  if (!title) return
  try {
    if (!projectStore.inbox) await projectStore.load()
    await tasksApi.create({ title, project: projectStore.inbox?.id })
    thought.value = ''
    pushToast('Noté.', 'success')
  } catch {
    // Le texte reste dans le champ : une pensée ne se perd pas.
    pushToast('Pas enregistré, ton texte est encore là.', 'error')
  }
}
</script>

<template>
  <main class="scene" :class="[moment, { mixed }]">
    <svg class="decor" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <circle class="astre" cx="905" cy="150" r="46" />
      <path class="loin" d="M0 520 C180 430 310 470 470 500 S800 400 950 440 1120 490 1200 450 V700 H0Z" />
      <path class="manoir" transform="translate(110 0)" d="M770 505 V432 l26 -34 26 34 V414 h64 v-30 l20 -28 20 28 v30 h44 v91Z" />
      <g class="fenetres" transform="translate(110 0)"><path d="M789 446h12v18h-12zM842 436h12v18h-12zM868 436h12v18h-12zM900 392h11v16h-11zM938 436h12v18h-12z" /></g>
      <path class="pres" d="M0 610 C220 520 420 590 640 585 S1010 520 1200 575 V700 H0Z" />
      <g class="feux"><circle cx="250" cy="560" r="3" /><circle cx="330" cy="520" r="2.4" /><circle cx="985" cy="545" r="3" /><circle cx="1060" cy="505" r="2.2" /><circle cx="700" cy="575" r="2.6" /></g>
    </svg>

    <section class="now">
      <template v-if="step">
        <Transition name="step" mode="out-in">
          <div :key="step.key">
            <h1>{{ step.text }}</h1>
            <p v-if="step.about" class="about">{{ step.about }}</p>
          </div>
        </Transition>
        <div class="answers">
          <button class="yes" :disabled="busy" @click="go">J'y vais</button>
          <button v-if="steps.length > 1" class="other" @click="another">Pas ça</button>
        </div>
        <ul v-if="mixed && next.length" class="next">
          <li v-for="s in next" :key="s.key">{{ s.text }}</li>
        </ul>
      </template>
      <template v-else-if="failed">
        <h1>Ta journée n'a pas pu se charger</h1>
        <div class="answers"><button class="yes" @click="load">Réessayer</button></div>
      </template>
      <h1 v-else-if="loaded">Rien ne t'attend pour l'instant</h1>
    </section>

    <footer>
      <form @submit.prevent="keep">
        <input v-model="thought" aria-label="Noter une pensée" placeholder="Une pensée à garder ?" />
      </form>
      <RouterLink to="/today">Ouvrir le classeur</RouterLink>
    </footer>
  </main>
</template>

<style scoped>
.scene {
  --sky: linear-gradient(#101a35, #2b3a5e 70%, #52557a); --far: #223052; --house: #182341; --near: #0f1830;
  --ink: #f5efe3; --glow: #ffd48a; --star: #f1ead6;
  position: relative; min-height: 100dvh; display: flex; flex-direction: column; overflow: hidden;
  background: var(--sky); color: var(--ink);
}
.dawn { --sky: linear-gradient(#38507e, #c78d91 62%, #f2c69c); --far: #6b6787; --house: #4b4a6c; --near: #35375a; --star: #ffe3b8; }
.day { --sky: linear-gradient(#2f6c9c, #6fa9c4 65%, #b8d6d2); --far: #3f7683; --house: #2f5a6b; --near: #234a55; --star: #fff3cf; }
.dusk { --sky: linear-gradient(#2a2f5c, #8d5a7c 60%, #e0936f); --far: #56436d; --house: #3b3159; --near: #292548; --star: #ffcf9a; }
.decor { position: absolute; inset: 0; width: 100%; height: 100%; }
.astre { fill: var(--star); opacity: .9; }
.loin { fill: var(--far); }
.manoir { fill: var(--house); }
.pres { fill: var(--near); }
.fenetres { fill: var(--glow); }
.day .fenetres { opacity: .25; }
.feux { fill: var(--glow); animation: drift 9s ease-in-out infinite alternate; }
.day .feux { display: none; }

.now {
  position: relative; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 28px; padding: 48px 24px 24px; text-align: center;
}
h1 {
  margin: 0 auto; max-width: 18em; font-size: clamp(28px, 5vw, 52px); font-weight: 600; line-height: 1.2;
  text-wrap: balance; overflow-wrap: anywhere; text-shadow: 0 1px 18px #0006;
}
.about { margin: 12px 0 0; font-size: 17px; text-shadow: 0 1px 10px #0008; }
.answers { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; }
button { font: inherit; font-size: 18px; min-height: 52px; padding: 0 28px; border-radius: 14px; cursor: pointer; }
.yes { background: var(--glow); color: #2a1f0c; border: 0; font-weight: 600; }
.yes:disabled { opacity: .6; cursor: default; }
.other { background: #0b132666; color: var(--ink); border: 1px solid #ffffff40; }
.other:hover { background: #0b1326a6; }
.next { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 8px; width: min(100%, 460px); }
.next li {
  padding: 12px 16px; border-radius: 12px; background: #0b132680; text-align: left;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
footer {
  position: relative; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 12px 20px;
  padding: 16px 24px calc(24px + env(safe-area-inset-bottom));
}
form { flex: 0 1 380px; }
input {
  box-sizing: border-box; width: 100%; min-height: 46px; padding: 0 16px; font: inherit; font-size: 16px;
  color: var(--ink); background: #0b132699; border: 1px solid #ffffff33; border-radius: 12px;
}
input::placeholder { color: #f5efe3b3; }
footer a { color: var(--ink); text-underline-offset: 4px; padding: 10px 0; }
button:focus-visible, input:focus-visible, footer a:focus-visible { outline: 3px solid var(--glow); outline-offset: 2px; }

.step-enter-active, .step-leave-active { transition: opacity .18s, transform .18s; }
.step-enter-from { opacity: 0; transform: translateY(10px); }
.step-leave-to { opacity: 0; transform: translateY(-10px); }
@keyframes drift { to { transform: translate(14px, -22px); opacity: .55; } }
@media (prefers-reduced-motion: reduce) {
  .feux { animation: none; }
  .step-enter-active, .step-leave-active { transition: none; }
}
</style>
