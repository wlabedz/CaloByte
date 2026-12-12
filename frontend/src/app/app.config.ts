import { registerLocaleData } from '@angular/common';
import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import localePl from '@angular/common/locales/pl';
import { ApplicationConfig, LOCALE_ID, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter, withHashLocation, withNavigationErrorHandler } from '@angular/router';

import { routes } from './app.routes';
import { authInterceptor } from './core/auth.interceptor';
import { reloadOnStaleChunk } from './core/stale-chunk';
import { HttpUserRepository } from './core/data/http-user-repository';
import { HttpMealRepository } from './core/data/http-meal-repository';
import { HttpProductRepository } from './core/data/http-product-repository';
import { HttpRecipeRepository } from './core/data/http-recipe-repository';
import { MealRepository } from './core/data/meal-repository';
import { ProductRepository } from './core/data/product-repository';
import { RecipeRepository } from './core/data/recipe-repository';
import { UserRepository } from './core/data/user-repository';

registerLocaleData(localePl);

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    // Adresy w postaci /#/history: GitHub Pages zna tylko index.html,
    // więc odświeżenie podstrony bez hasha kończyłoby się błędem 404.
    // Po deployu stara karta nie znajdzie starych chunków: przeładuj ją (core/stale-chunk.ts).
    provideRouter(
      routes,
      withHashLocation(),
      withNavigationErrorHandler((error) => void reloadOnStaleChunk(error)),
    ),
    provideHttpClient(withFetch(), withInterceptors([authInterceptor])),
    { provide: LOCALE_ID, useValue: 'pl' },
    { provide: MealRepository, useClass: HttpMealRepository },
    { provide: RecipeRepository, useClass: HttpRecipeRepository },
    { provide: ProductRepository, useClass: HttpProductRepository },
    { provide: UserRepository, useClass: HttpUserRepository },
  ],
};
