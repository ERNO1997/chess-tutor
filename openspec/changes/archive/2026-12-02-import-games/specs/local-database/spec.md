# Spec Delta

## ADDED Requirements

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
