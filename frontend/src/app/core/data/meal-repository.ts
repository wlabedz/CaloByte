import { Observable } from 'rxjs';

import { DailyTargets, Meal, MealEstimate, MealInput } from '../models';

/** Zakres `eaten_at`: `from` włącznie, `to` wyłącznie. */
export interface MealRange {
  from: Date;
  to: Date;
}

/**
 * Jedyna droga, którą widoki pobierają i zmieniają posiłki. Implementację wybiera provider
 * w app.config.ts (klient HTTP do FastAPI).
 */
export abstract class MealRepository {
  abstract getTargets(): Observable<DailyTargets>;
  /** Posiłki zalogowanego użytkownika, chronologicznie; bez zakresu wszystkie. */
  abstract getMeals(range?: MealRange): Observable<Meal[]>;
  abstract getMeal(id: string): Observable<Meal>;
  abstract createMeal(meal: MealInput): Observable<Meal>;
  /** Zastępuje dane posiłku i wszystkie jego składniki. */
  abstract updateMeal(id: string, meal: MealInput): Observable<Meal>;
  abstract deleteMeal(id: string): Observable<void>;
  /** Szacunek składników i makro z opisu posiłku (LLM); niczego nie zapisuje. */
  abstract parseMeal(description: string): Observable<MealEstimate>;
}
