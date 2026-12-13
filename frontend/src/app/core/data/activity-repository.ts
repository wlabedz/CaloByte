import { Observable } from 'rxjs';

import { Activity, ActivityInput, ActivityRate } from '../models';

/** Zakres `performed_at`: `from` włącznie, `to` wyłącznie. */
export interface ActivityRange {
  from: Date;
  to: Date;
}

/** Aktywności zalogowanego użytkownika; implementację wybiera provider w app.config.ts. */
export abstract class ActivityRepository {
  abstract getActivities(range: ActivityRange): Observable<Activity[]>;
  /** Szacowane kcal na minutę dla każdego rodzaju aktywności, według wagi z profilu. */
  abstract getRates(): Observable<ActivityRate[]>;
  abstract createActivity(activity: ActivityInput): Observable<Activity>;
  abstract deleteActivity(id: string): Observable<void>;
}
