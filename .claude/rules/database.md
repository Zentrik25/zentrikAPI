# Database Conventions

## ORM

- SQLAlchemy 2.0 async style: `AsyncSession`, `select()`, `async with session.begin()`
- Declarative base from `app/shared/db/base.py`
- All models extend `Base` and mixins: `TimestampMixin`, optionally `TenantMixin`

## Models

```python
class MyModel(Base, TimestampMixin, TenantMixin):
    __tablename__ = "my_table"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
```

- Use `Mapped[]` type annotations (not `Column()`)
- UUID primary keys, never auto-increment integers
- `tenant_id` on every tenant-scoped table, indexed
- `created_at`, `updated_at` via `TimestampMixin`
- Foreign keys explicitly named, indexed

## Migrations

- Alembic with `--autogenerate`
- Migration file naming: `<module>_<brief_description>`
- Always verify `downgrade()` works
- No data migrations in schema migrations — use separate scripts

## Queries

- All tenant-scoped queries MUST filter by `tenant_id`
- Use `selectinload()` for eager loading relationships
- Paginate with `.limit()` and `.offset()`
- No raw SQL in application code — use views for complex queries

## Session

- One session per request via `get_db` dependency
- Unit of work pattern from `app/shared/db/unit_of_work.py`
- Commit at service layer, not in route handlers
