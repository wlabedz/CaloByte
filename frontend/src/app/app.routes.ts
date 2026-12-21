import { Routes } from '@angular/router';

import { authGuard } from './core/auth.guard';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
  {
    path: 'dashboard',
    title: 'Pulpit · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
  },
  {
    path: 'meals/new',
    title: 'Dodaj posiłek · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/add-meal/add-meal.component').then((m) => m.AddMealComponent),
  },
  {
    path: 'meals/:id/edit',
    title: 'Edycja posiłku · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/add-meal/add-meal.component').then((m) => m.AddMealComponent),
  },
  {
    path: 'history',
    title: 'Historia · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/history/history.component').then((m) => m.HistoryComponent),
  },
  {
    path: 'stats',
    title: 'Statystyki · CaloByte',
    canActivate: [authGuard],
    loadComponent: () => import('./features/stats/stats.component').then((m) => m.StatsComponent),
  },
  {
    path: 'recipes',
    title: 'Przepisy · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/recipes/recipe-list/recipe-list.component').then(
        (m) => m.RecipeListComponent,
      ),
  },
  {
    path: 'recipes/new',
    title: 'Nowy przepis · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/recipes/recipe-form/recipe-form.component').then(
        (m) => m.RecipeFormComponent,
      ),
  },
  {
    path: 'recipes/:id/edit',
    title: 'Edycja przepisu · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/recipes/recipe-form/recipe-form.component').then(
        (m) => m.RecipeFormComponent,
      ),
  },
  {
    path: 'recipes/:id',
    title: 'Przepis · CaloByte',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./features/recipes/recipe-detail/recipe-detail.component').then(
        (m) => m.RecipeDetailComponent,
      ),
  },
  {
    path: 'profile',
    title: 'Profil i logowanie · CaloByte',
    loadComponent: () =>
      import('./features/profile/profile.component').then((m) => m.ProfileComponent),
  },
  {
    path: 'chat',
    title: 'Czat · CaloByte',
    canActivate: [authGuard],
    loadComponent: () => import('./features/chat/chat.component').then((m) => m.ChatComponent),
  },
  { path: '**', redirectTo: 'dashboard' },
];
