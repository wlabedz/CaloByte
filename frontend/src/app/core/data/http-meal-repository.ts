import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../../../environments/api-url';
import { DailyTargets, Meal, MealEstimate, MealInput } from '../models';
import { MealRange, MealRepository } from './meal-repository';

@Injectable()
export class HttpMealRepository extends MealRepository {
  private readonly http = inject(HttpClient);

  override getTargets(): Observable<DailyTargets> {
    return this.http.get<DailyTargets>(`${API_URL}/auth/me/targets`);
  }

  override getMeals(range?: MealRange): Observable<Meal[]> {
    // toISOString() jest w UTC, ale z oznaczeniem strefy (Z), więc backend porówna poprawnie.
    const params = range
      ? new HttpParams().set('from', range.from.toISOString()).set('to', range.to.toISOString())
      : undefined;
    return this.http.get<Meal[]>(`${API_URL}/meals`, { params });
  }

  override getMeal(id: string): Observable<Meal> {
    return this.http.get<Meal>(`${API_URL}/meals/${encodeURIComponent(id)}`);
  }

  override createMeal(meal: MealInput): Observable<Meal> {
    return this.http.post<Meal>(`${API_URL}/meals`, meal);
  }

  override updateMeal(id: string, meal: MealInput): Observable<Meal> {
    return this.http.put<Meal>(`${API_URL}/meals/${encodeURIComponent(id)}`, meal);
  }

  override deleteMeal(id: string): Observable<void> {
    return this.http.delete<void>(`${API_URL}/meals/${encodeURIComponent(id)}`);
  }

  override parseMeal(description: string): Observable<MealEstimate> {
    return this.http.post<MealEstimate>(`${API_URL}/meals/parse-ai`, { description });
  }
}
