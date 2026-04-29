@echo off

echo Creating Phase A structure...

REM Root folders
mkdir app
mkdir alembic\versions

REM App core
type nul > app\main.py

REM Bootstrap
mkdir app\bootstrap
type nul > app\bootstrap\app_factory.py
type nul > app\bootstrap\routing.py
type nul > app\bootstrap\middleware.py
type nul > app\bootstrap\exception_handlers.py
type nul > app\bootstrap\lifespan.py

REM Shared kernel
mkdir app\shared\kernel
type nul > app\shared\kernel\config.py
type nul > app\shared\kernel\logging.py
type nul > app\shared\kernel\security.py
type nul > app\shared\kernel\constants.py
type nul > app\shared\kernel\enums.py
type nul > app\shared\kernel\exceptions.py

REM Shared DB
mkdir app\shared\db
type nul > app\shared\db\base.py
type nul > app\shared\db\session.py

REM Shared API
mkdir app\shared\api
type nul > app\shared\api\deps.py
type nul > app\shared\api\responses.py
type nul > app\shared\api\errors.py

REM Root config files
type nul > pyproject.toml
type nul > alembic.ini
type nul > .env.example
type nul > README.md

echo Phase A structure created successfully!
pause