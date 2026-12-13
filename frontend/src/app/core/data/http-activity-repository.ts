import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../../../environments/api-url';
import { Activity, ActivityInput, ActivityRate } from '../models';
import { ActivityRange, ActivityRepository } from './activity-repository';

@Injectable()
export class HttpActivityRepository extends ActivityRepository {
  private readonly http = inject(HttpClient);

  override getActivities(range: ActivityRange): Observable<Activity[]> {
    const params = new HttpParams()
      .set('from', range.from.toISOString())
      .set('to', range.to.toISOString());
    return this.http.get<Activity[]>(`${API_URL}/activities`, { params });
  }

  override getRates(): Observable<ActivityRate[]> {
    return this.http.get<ActivityRate[]>(`${API_URL}/activities/rates`);
  }

  override createActivity(activity: ActivityInput): Observable<Activity> {
    return this.http.post<Activity>(`${API_URL}/activities`, activity);
  }

  override deleteActivity(id: string): Observable<void> {
    return this.http.delete<void>(`${API_URL}/activities/${encodeURIComponent(id)}`);
  }
}
