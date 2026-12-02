# local-database Specification

## Purpose
Owns chess-tutor's local SQLite database: where it lives, how connections behave, and how its schema is created and upgraded through ordered, versioned migrations.

## Requirements

### Requirement: Database file at the configured path
The system SHALL store all data in a single SQLite file at the configured database path, creating the file and its parent directory if they do not exist.

#### Scenario: First run creates the database
- **WHEN** `chess-tutor init-db` runs and the configured database file does not exist
- **THEN** the file is created at the configured path

### Requirement: Ordered schema migrations
The system SHALL upgrade the schema by applying each numbered migration newer than the database's recorded schema version, in ascending order, each in its own transaction, and SHALL record the new version after each one.

#### Scenario: Fresh database is fully migrated
- **WHEN** migrations run on an empty database
- **THEN** every migration is applied and the recorded schema version equals the highest migration number

#### Scenario: Re-running migrations is a no-op
- **WHEN** migrations run on a database already at the latest version
- **THEN** no migration is applied and the data is unchanged

#### Scenario: Failed migration leaves the previous version
- **WHEN** a migration fails partway
- **THEN** its changes are rolled back, the recorded version stays at the previous migration, and the command exits with an error naming the failing migration

### Requirement: Initial schema
The first migration SHALL create the tables `games`, `moves`, `tags`, `puzzles`, `notes`, `jobs` and `cache`.

#### Scenario: Tables exist after init
- **WHEN** `chess-tutor init-db` completes on a new database
- **THEN** all seven tables exist in the database

### Requirement: Connection settings
Every connection the system opens SHALL enforce foreign keys and use write-ahead logging.

#### Scenario: Foreign keys enforced
- **WHEN** a row is inserted into `moves` referencing a game id that does not exist
- **THEN** the insert is rejected

### Requirement: Database files are not committed
The repository SHALL ignore `*.sqlite` files and `*.pgn` files outside `tests/fixtures/` in version control.

#### Scenario: Local database is ignored
- **WHEN** `git status` runs after `chess-tutor init-db` created `chess-tutor.sqlite`
- **THEN** the database file is not listed as untracked
