import { Observable } from 'rxjs';

import { AuthSession, Registration, User } from '../models';

/** Konta i logowanie; implementację wybiera provider w app.config.ts. */
export abstract class UserRepository {
  /** Rejestracja; nowe konto od razu jest zalogowane. */
  abstract createUser(registration: Registration): Observable<AuthSession>;
  /** Logowanie e-mailem i hasłem; zły e-mail albo hasło kończy się błędem 401. */
  abstract login(email: string, password: string): Observable<AuthSession>;
  /** Kończy sesję po stronie backendu. */
  abstract logout(): Observable<void>;
  /** Pełny profil zalogowanego użytkownika (`GET /auth/me`). */
  abstract me(): Observable<User>;
}
