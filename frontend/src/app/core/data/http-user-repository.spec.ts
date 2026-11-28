import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_URL } from '../../../environments/api-url';
import { REGISTRATION, buildUser } from '../../../testing/user-fixtures';
import { AuthSession } from '../models';
import { HttpUserRepository } from './http-user-repository';

describe('HttpUserRepository', () => {
  let repository: HttpUserRepository;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [HttpUserRepository, provideHttpClient(), provideHttpClientTesting()],
    });
    repository = TestBed.inject(HttpUserRepository);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('registers with POST /users and returns the session', () => {
    const session: AuthSession = { token: 'tok', user: buildUser({ id: 'u1' }) };
    let result: AuthSession | undefined;

    repository.createUser(REGISTRATION).subscribe((created) => (result = created));
    const request = http.expectOne({ method: 'POST', url: `${API_URL}/users` });
    expect(request.request.body).toEqual(REGISTRATION);
    request.flush(session);

    expect(result).toEqual(session);
  });

  it('logs in with e-mail and password via POST /auth/login', () => {
    repository.login('anna@example.com', 'tajne-haslo').subscribe();

    const request = http.expectOne({ method: 'POST', url: `${API_URL}/auth/login` });
    expect(request.request.body).toEqual({ email: 'anna@example.com', password: 'tajne-haslo' });
    request.flush({ token: 'tok', user: buildUser({ id: 'u1' }) });
  });

  it('ends the session with POST /auth/logout', () => {
    repository.logout().subscribe();

    http.expectOne({ method: 'POST', url: `${API_URL}/auth/logout` }).flush(null);
  });

  it('loads the logged-in profile from GET /auth/me', () => {
    repository.me().subscribe();

    http.expectOne({ method: 'GET', url: `${API_URL}/auth/me` }).flush(buildUser({ id: 'u1' }));
  });
});
