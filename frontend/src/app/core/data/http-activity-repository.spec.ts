import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_URL } from '../../../environments/api-url';
import { ActivityInput } from '../models';
import { HttpActivityRepository } from './http-activity-repository';

describe('HttpActivityRepository', () => {
  let repository: HttpActivityRepository;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [HttpActivityRepository, provideHttpClient(), provideHttpClientTesting()],
    });
    repository = TestBed.inject(HttpActivityRepository);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads activities within a time range and the kcal rates', () => {
    repository
      .getActivities({
        from: new Date('2026-12-12T23:00:00Z'),
        to: new Date('2026-12-13T23:00:00Z'),
      })
      .subscribe();
    const request = http.expectOne((r) => r.url === `${API_URL}/activities`);
    expect(request.request.params.get('from')).toBe('2026-12-12T23:00:00.000Z');
    expect(request.request.params.get('to')).toBe('2026-12-13T23:00:00.000Z');
    request.flush([]);

    repository.getRates().subscribe();
    http.expectOne({ method: 'GET', url: `${API_URL}/activities/rates` }).flush([]);
  });

  it('creates and deletes activities', () => {
    const activity: ActivityInput = {
      activity_type: 'running',
      duration_min: 30,
      kcal: 300,
      performed_at: '2026-12-13T17:00:00.000Z',
    };
    repository.createActivity(activity).subscribe();
    const created = http.expectOne({ method: 'POST', url: `${API_URL}/activities` });
    expect(created.request.body).toEqual(activity);
    created.flush({});

    repository.deleteActivity('a1').subscribe();
    http.expectOne({ method: 'DELETE', url: `${API_URL}/activities/a1` }).flush(null);
  });
});
