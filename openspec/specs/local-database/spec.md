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

### Requirement: Game and move detail schema
The second migration SHALL add to `games` the columns `color`, `my_rating`, `opp_rating`, `opening_eco` and `played_at`, and to `moves` the columns `eval_before_cp`, `eval_after_cp`, `best_move`, `class`, `phase`, `gap_to_2nd_cp` and `time_spent_ms`, all nullable, keeping every existing row.

#### Scenario: Upgrade keeps existing games
- **WHEN** migrations run on a database at version 1 that holds a game and its moves
- **THEN** the database reaches version 2, the game and moves are still there, and their new columns are NULL

#### Scenario: New columns on a fresh database
- **WHEN** `chess-tutor init-db` completes on a new database
- **THEN** `games` and `moves` have every column listed above

### Requirement: Archive tracking table
The second migration SHALL create a table `archives` keyed by archive URL that records the archive's year and month, when it was last fetched, and how many games it held.

#### Scenario: Archive table exists
- **WHEN** `chess-tutor init-db` completes on a new database
- **THEN** a table `archives` exists with the columns `url` (primary key), `year_month`, `fetched_at` and `game_count`

### Requirement: Job progress
The second migration SHALL add a nullable `progress` column to `jobs` holding a job's progress as JSON.

#### Scenario: Progress column exists
- **WHEN** migrations run on a database at version 1
- **THEN** `jobs` has a `progress` column and existing jobs have it NULL
