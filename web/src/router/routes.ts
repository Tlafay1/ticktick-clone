import type { RouteRecordRaw } from 'vue-router'
import { readHome } from '@/lib/home'

export const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true },
  },
  // L'accueil choisi dans les réglages, sur cet appareil ; la liste du jour par défaut.
  { path: '/', redirect: () => (readHome() === 'classic' ? '/today' : '/scene') },
  { path: '/scene',     name: 'scene',      component: () => import('@/views/SceneView.vue') },
  {
    path: '/:smartList(today|tomorrow|next7|all|completed|inbox|trash)',
    name: 'smart-list',
    component: () => import('@/views/AppView.vue'),
  },
  {
    path: '/project/:id',
    name: 'project',
    component: () => import('@/views/AppView.vue'),
  },
  {
    path: '/task/:id',
    name: 'task',
    component: () => import('@/views/AppView.vue'),
  },
  {
    path: '/tag/:id',
    name: 'tag',
    component: () => import('@/views/AppView.vue'),
  },
  { path: '/habits',    name: 'habits',     component: () => import('@/views/HabitsView.vue') },
  { path: '/focus',     name: 'focus',      component: () => import('@/views/FocusView.vue') },
  { path: '/stats',     name: 'stats',      component: () => import('@/views/StatsView.vue') },
  { path: '/countdown', name: 'countdown',  component: () => import('@/views/CountdownView.vue') },
  // Méthode d'organisation (modules 36 à 41)
  { path: '/review',    name: 'review',     component: () => import('@/views/ReviewView.vue') },
  { path: '/proposals', name: 'proposals',  component: () => import('@/views/ProposalsView.vue') },
  { path: '/settings',  name: 'settings',   component: () => import('@/views/SettingsView.vue') },
  // Fenêtre « Saisie rapide » d'Electron (Ctrl+Maj+A global)
  { path: '/quick-add', name: 'quick-add',  component: () => import('@/views/QuickAddWindowView.vue') },
  { path: '/calendar',  name: 'calendar',   component: () => import('@/views/CalendarView.vue') },
  { path: '/timeline',  name: 'timeline',   component: () => import('@/views/TimelineView.vue') },
  { path: '/eisenhower',name: 'eisenhower', component: () => import('@/views/EisenhowerView.vue') },
  {
    path: '/project/:id/kanban',
    name: 'kanban',
    component: () => import('@/views/KanbanView.vue'),
  },
  { path: '/:pathMatch(.*)*', redirect: '/today' },
]
