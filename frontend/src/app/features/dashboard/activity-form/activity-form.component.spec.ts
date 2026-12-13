import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { buildActivity } from '../../../../testing/activity-fixtures';
import { ActivityRepository } from '../../../core/data/activity-repository';
import { ActivityFormComponent } from './activity-form.component';

describe('ActivityFormComponent', () => {
  const getRates = vi.fn();
  const createActivity = vi.fn();
  let fixture: ComponentFixture<ActivityFormComponent>;
  let element: HTMLElement;

  const input = (id: string) => element.querySelector<HTMLInputElement>(`#${id}`)!;
  const type = async (id: string, value: string, event = 'input') => {
    input(id).value = value;
    input(id).dispatchEvent(new Event(event));
    await fixture.whenStable();
  };
  const submit = async () => {
    element.querySelector('form')!.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
  };
  const create = async () => {
    fixture = TestBed.createComponent(ActivityFormComponent);
    element = fixture.nativeElement;
    await fixture.whenStable();
  };

  beforeEach(() => {
    getRates.mockReset();
    getRates.mockReturnValue(
      of([
        { activity_type: 'running', kcal_per_min: 8 },
        { activity_type: 'yoga', kcal_per_min: 1.5 },
      ]),
    );
    createActivity.mockReset();
    createActivity.mockReturnValue(of(buildActivity({ id: 'a1' })));
    TestBed.configureTestingModule({
      imports: [ActivityFormComponent],
      providers: [{ provide: ActivityRepository, useValue: { getRates, createActivity } }],
    });
  });

  it('suggests kcal from the type and duration', async () => {
    await create();
    expect(input('activity-kcal').value).toBe('240');

    await type('activity-duration', '60');
    expect(input('activity-kcal').value).toBe('480');

    await type('activity-type', 'yoga', 'change');
    expect(input('activity-kcal').value).toBe('90');
  });

  it("keeps the user's own kcal when the duration changes", async () => {
    await create();
    await type('activity-kcal', '333');
    await type('activity-duration', '60');

    expect(input('activity-kcal').value).toBe('333');
  });

  it('saves the activity and hands it over', async () => {
    await create();
    const created = vi.fn();
    fixture.componentInstance.created.subscribe(created);
    await submit();

    expect(createActivity).toHaveBeenCalledWith({
      activity_type: 'running',
      duration_min: 30,
      kcal: 240,
      performed_at: expect.stringMatching(/Z$/),
    });
    expect(created).toHaveBeenCalledWith(buildActivity({ id: 'a1' }));
  });

  it('does not save invalid values', async () => {
    await create();
    await type('activity-duration', '0');
    await submit();

    expect(createActivity).not.toHaveBeenCalled();
    expect(element.querySelector('#activity-duration-error')).not.toBeNull();
  });

  it('still works with typed-in kcal when the rates fail', async () => {
    getRates.mockReturnValue(throwError(() => new Error('500')));
    await create();
    await type('activity-kcal', '200');
    await submit();

    expect(createActivity).toHaveBeenCalledWith(expect.objectContaining({ kcal: 200 }));
  });

  it('shows a message when saving fails', async () => {
    createActivity.mockReturnValue(throwError(() => new Error('500')));
    await create();
    await submit();

    expect(element.querySelector('[role="alert"]')?.textContent).toContain(
      'Nie udało się zapisać aktywności',
    );
  });
});
