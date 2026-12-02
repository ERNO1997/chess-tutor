# game-import Specification

## Purpose
Imports the configured user's games from the public Chess.com API into the local database, with the per-game and per-move detail later analysis needs, safely and repeatably.

## Requirements

### Requirement: Archive selection
A sync SHALL read the configured user's list of monthly archives and process them newest first. It SHALL skip a month only when that month was recorded as fetched at or after the start of the following month (UTC), so the current month and a month fetched before it ended are always fetched again.

#### Scenario: Past month fetched after it ended is skipped
- **WHEN** a sync runs and the archive for 2026-10 was recorded as fetched on 2026-11-03
- **THEN** no request is sent for the 2026-10 archive

#### Scenario: Current month is always refetched
- **WHEN** a sync runs on 2026-12-15 and the archive for 2026-12 was recorded as fetched on 2026-12-10
- **THEN** the 2026-12 archive is requested again

#### Scenario: Month fetched before it ended is refetched
- **WHEN** a sync runs on 2026-12-02 and the archive for 2026-11 was recorded as fetched on 2026-11-30
- **THEN** the 2026-11 archive is requested again

#### Scenario: Newest first
- **WHEN** the archive list contains 2026-10, 2026-11 and 2026-12 and none were fetched
- **THEN** they are requested in the order 2026-12, 2026-11, 2026-10

### Requirement: Polite HTTP access
The system SHALL send Chess.com requests one at a time, never in parallel, each with a `User-Agent` of `chess-tutor/<version>` followed by ` (+<contact>)` when the `contact` setting is set.

#### Scenario: User-Agent with contact
- **WHEN** `contact` is `me@example.com` and a sync sends a request
- **THEN** the request's `User-Agent` is `chess-tutor/0.1.0 (+me@example.com)`

#### Scenario: User-Agent without contact
- **WHEN** `contact` is empty and a sync sends a request
- **THEN** the request's `User-Agent` is `chess-tutor/0.1.0`

### Requirement: Transient errors are retried
The system SHALL retry a request that answers 429 or a 5xx status, or fails with a network error or timeout, up to 3 more times with increasing waits, and SHALL treat it as failed after that.

#### Scenario: Rate limit then success
- **WHEN** a monthly archive answers 429 once and then 200
- **THEN** the month is imported and the sync reports no error for it

#### Scenario: Persistent server error
- **WHEN** a monthly archive answers 503 on all 4 attempts
- **THEN** that month counts as failed

### Requirement: Failed months are not recorded
A month whose archive could not be fetched or stored SHALL NOT be recorded as fetched, and the sync SHALL go on with the remaining months and end as failed, naming the failed months.

#### Scenario: One month fails
- **WHEN** a sync processes three months and the second fails after its retries
- **THEN** the first and third months are imported and recorded, the second is not recorded, and the sync ends as failed naming the second month

### Requirement: Unknown user
The system SHALL fail a sync with the message `unknown Chess.com user: <username>` when the archive list request answers 404, and SHALL fail it before any request when no username is configured.

#### Scenario: Username does not exist
- **WHEN** the archive list for the configured username answers 404
- **THEN** the sync fails with `unknown Chess.com user: <username>` and nothing is stored

### Requirement: Standard chess only
The system SHALL import only games whose rules are standard chess and SHALL skip every variant game without error.

#### Scenario: Chess960 game skipped
- **WHEN** a monthly archive contains one standard game and one Chess960 game
- **THEN** only the standard game is stored

### Requirement: Game fields
For each imported game the system SHALL store its Chess.com id, URL, time class, time control, players, result, PGN, end time, start time (`played_at`, UTC), ECO code, the user's color, and the user's and opponent's ratings, matching the user to a player by case-insensitive username.

#### Scenario: User plays black
- **WHEN** the configured username is `alice` and a game has white `Bob` (1500) and black `Alice` (1450)
- **THEN** the stored game has color `black`, my_rating 1450 and opp_rating 1500

### Requirement: Move fields
For each imported game the system SHALL store one move row per ply with its SAN, the FEN of the position before the move, the mover's remaining clock in milliseconds from the `[%clk]` comment, and the time spent: the mover's previous clock minus this clock plus the increment, using the base time for each side's first move. Clock and time spent SHALL be NULL when the PGN has no clock, and for daily games (time control `1/<seconds>`), whose `[%clk]` comments are not a remaining game clock.

#### Scenario: Clock and time spent
- **WHEN** a 600+5 game's white moves have `[%clk 0:10:00]` and then `[%clk 0:09:47]`
- **THEN** white's first move has clock_ms 600000 and time_spent_ms 5000, and white's second move has clock_ms 587000 and time_spent_ms 18000

#### Scenario: No clock comments
- **WHEN** a game's PGN has no `[%clk]` comments
- **THEN** its moves are stored with clock_ms and time_spent_ms NULL

#### Scenario: Daily game with clock comments
- **WHEN** a daily game (time control `1/86400`) has `[%clk]` comments on its moves
- **THEN** its moves are stored with clock_ms and time_spent_ms NULL

#### Scenario: Analysis columns left empty
- **WHEN** a game is imported
- **THEN** every move's eval_before_cp, eval_after_cp, best_move, class, phase and gap_to_2nd_cp are NULL

### Requirement: Re-imports keep existing data
The system SHALL never overwrite or delete a game or its moves that are already stored; importing the same game again SHALL leave it unchanged.

#### Scenario: Refetching the current month
- **WHEN** a game already stored has a move whose eval_before_cp was set, and its month is fetched again
- **THEN** the game is not inserted twice and the move's eval_before_cp is unchanged

### Requirement: Sync progress
A sync SHALL report its progress as the number of months processed, the number of months to process (those not skipped), and the number of new games stored so far.

#### Scenario: Progress after one month
- **WHEN** a sync has 3 months to process and has finished the first, which held 12 new games
- **THEN** its progress is months_done 1, months_total 3, games_new 12

### Requirement: Foreground sync command
`chess-tutor sync` SHALL run a sync in the foreground, print one line per processed month with its number of new games, then a summary line, and exit 0 on success and non-zero when the sync fails.

#### Scenario: Successful command
- **WHEN** a user runs `chess-tutor sync` and two months are processed without error
- **THEN** two month lines and a summary with the total of new games are printed, and the command exits 0

#### Scenario: Command without username
- **WHEN** a user runs `chess-tutor sync` and no username is configured
- **THEN** an error naming the `username` setting is printed and the command exits non-zero
