import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { API_URL } from '../../environments/api-url';
import { ActiveUserService } from './active-user.service';

/**
 * Dokleja token sesji zalogowanego użytkownika do zapytań do naszego API. Gdy backend go nie
 * przyjmie (401: sesja wygasła, wylogowano gdzie indziej, konto usunięte), wylogowuje
 * i odsyła na stronę logowania.
 */
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith(API_URL)) {
    return next(request);
  }
  const activeUser = inject(ActiveUserService);
  const router = inject(Router);
  const user = activeUser.user();
  const withToken = user
    ? request.clone({ setHeaders: { Authorization: `Bearer ${user.token}` } })
    : request;
  return next(withToken).pipe(
    catchError((error: unknown) => {
      if (user && error instanceof HttpErrorResponse && error.status === 401) {
        activeUser.logout();
        void router.navigate(['/profile']);
      }
      return throwError(() => error);
    }),
  );
};
