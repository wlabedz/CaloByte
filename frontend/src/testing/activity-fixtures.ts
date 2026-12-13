import { Activity } from '../app/core/models';
import { daysAgo } from './meal-fixtures';

export function buildActivity(overrides: Partial<Activity> & Pick<Activity, 'id'>): Activity {
  return {
    user_id: 'test-user',
    activity_type: 'running',
    duration_min: 30,
    kcal: 300,
    performed_at: daysAgo(0, 18).toISOString(),
    ...overrides,
  };
}
