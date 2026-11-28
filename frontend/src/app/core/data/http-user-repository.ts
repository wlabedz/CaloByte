import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { API_URL } from '../../../environments/api-url';
import { AuthSession, Registration, User } from '../models';
import { UserRepository } from './user-repository';

@Injectable()
export class HttpUserRepository extends UserRepository {
  private readonly http = inject(HttpClient);

  override createUser(registration: Registration): Observable<AuthSession> {
    return this.http.post<AuthSession>(`${API_URL}/users`, registration);
  }

  override login(email: string, password: string): Observable<AuthSession> {
    return this.http.post<AuthSession>(`${API_URL}/auth/login`, { email, password });
  }

  override logout(): Observable<void> {
    return this.http.post<void>(`${API_URL}/auth/logout`, null);
  }

  override me(): Observable<User> {
    return this.http.get<User>(`${API_URL}/auth/me`);
  }
}
