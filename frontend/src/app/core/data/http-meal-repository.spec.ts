import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_URL } from '../../../environments/api-url';
import { MealInput } from '../models';
import { HttpMealRepository } from './http-meal-repository';

describe('HttpMealRepository', () => {
  let repository: HttpMealRepository;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [HttpMealRepository, provideHttpClient(), provideHttpClientTesting()],
    });
    repository = TestBed.inject(HttpMealRepository);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads targets computed from the profile', () => {
    repository.getTargets().subscribe();

    http.expectOne({ method: 'GET', url: `${API_URL}/auth/me/targets` }).flush({});
  });

  it('loads meals, optionally within a time range', () => {
    repository.getMeals().subscribe();
    http.expectOne({ method: 'GET', url: `${API_URL}/meals` }).flush([]);

    repository
      .getMeals({ from: new Date('2026-11-27T23:00:00Z'), to: new Date('2026-11-28T23:00:00Z') })
      .subscribe();
    const request = http.expectOne((r) => r.url === `${API_URL}/meals`);
    expect(request.request.params.get('from')).toBe('2026-11-27T23:00:00.000Z');
    expect(request.request.params.get('to')).toBe('2026-11-28T23:00:00.000Z');
    request.flush([]);
  });

  it('creates, deletes and parses meals', () => {
    const meal: MealInput = {
      name: 'Owsianka',
      meal_type: 'breakfast',
      eaten_at: '2026-11-28T08:00:00.000Z',
      raw_prompt: null,
      items: [],
    };
    repository.createMeal(meal).subscribe();
    const created = http.expectOne({ method: 'POST', url: `${API_URL}/meals` });
    expect(created.request.body).toEqual(meal);
    created.flush({});

    repository.deleteMeal('m1').subscribe();
    http.expectOne({ method: 'DELETE', url: `${API_URL}/meals/m1` }).flush(null);

    repository.parseMeal('owsianka').subscribe();
    const parsed = http.expectOne({ method: 'POST', url: `${API_URL}/meals/parse-ai` });
    expect(parsed.request.body).toEqual({ description: 'owsianka' });
    parsed.flush({ name: '', items: [] });
  });
});
