# ADR-005: Layers and dependency injection

**Status:** accepted

## Context
Rules: keep routes, services and data access separate; no SQL outside data access; dependencies passed in, not created inside the classes that use them. If FastAPI's `Depends` is used, I must be able to explain it.

## Decision
- Three layers, same as Week 2: **routes** (`app/api/routes`) → **services** (`app/services`) → **repositories** (`app/repositories`). Routes are as thin as Week 2's controllers.
- Services depend on **Protocols** (`app/services/interfaces.py`), not on concrete classes. Python checks Protocols structurally: any object with the right methods fits. The real repositories and the test fakes both fit without inheriting from anything.
- **Wiring** happens in exactly four places:
  - `create_app()`: long-lived objects (engine/session factory, password hasher, token service) built once and stored on `app.state`;
  - `app/api/dependencies.py`: per-request objects (Session, repositories, services, current user), using `Depends`;
  - `scripts/seed.py`: by hand, same constructors;
  - `tests/conftest.py`: by hand, with fakes.
- **How `Depends` works**: FastAPI inspects a route's parameters. For `Annotated[X, Depends(fn)]` it calls `fn` first, recursively resolving `fn`'s own `Depends` parameters, and passes the result in. Results are cached for the duration of one request, so `UserRepository` and `TaskRepository` share a Session. A dependency that `yield`s runs its code after `yield` when the request is finished, which is where the Session is closed.

## Consequences
- + Services are testable without a database (ADR-007).
- + Swapping PostgreSQL for something else would only touch repositories and `db/`.
- − More files than a "routes talk to the DB" app. Acceptable: the structure is the point of the exercise.
