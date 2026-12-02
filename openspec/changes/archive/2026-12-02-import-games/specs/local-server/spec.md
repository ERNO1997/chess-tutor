# Spec Delta

## MODIFIED Requirements

### Requirement: Command line entry point
The system SHALL install a `chess-tutor` command with the subcommands `serve`, `init-db` and `sync`, and SHALL print usage and exit non-zero for an unknown subcommand.

#### Scenario: Initialize database from the CLI
- **WHEN** a user runs `chess-tutor init-db`
- **THEN** the database is created and migrated, the command prints the schema version, and exits 0

#### Scenario: Unknown subcommand
- **WHEN** a user runs `chess-tutor frobnicate`
- **THEN** usage is printed and the command exits with a non-zero status

#### Scenario: Sync subcommand listed
- **WHEN** a user runs `chess-tutor --help`
- **THEN** `serve`, `init-db` and `sync` are listed

## ADDED Requirements

### Requirement: Start a sync over HTTP
The server SHALL answer `POST /sync` by starting a background game sync recorded as a job of kind `sync` and returning 202 with the job id. While a sync job is queued or running it SHALL return 202 with that job's id instead of starting another. It SHALL return 400 when no username is configured.

#### Scenario: Start a sync
- **WHEN** a client sends `POST /sync` and no sync job is running
- **THEN** the response is 202 with JSON `{"job_id": <id>}` and a `sync` job with that id exists

#### Scenario: Sync already running
- **WHEN** a client sends `POST /sync` while sync job 7 is running
- **THEN** the response is 202 with `{"job_id": 7}` and no new job is created

#### Scenario: No username
- **WHEN** a client sends `POST /sync` and the username setting is empty
- **THEN** the response is 400 with an error naming the `username` setting and no job is created

### Requirement: Job status endpoint
The server SHALL answer `GET /jobs/{id}` with 200 and the job's id, kind, status, error and progress (for a sync: `months_done`, `months_total`, `games_new`), and with 404 for an unknown id.

#### Scenario: Finished sync job
- **WHEN** a client requests `GET /jobs/{id}` for a sync job that finished
- **THEN** the response is 200 with `status` `done`, `error` null and the final progress

#### Scenario: Unknown job
- **WHEN** a client requests `GET /jobs/999` and no such job exists
- **THEN** the response is 404

### Requirement: Interrupted jobs are failed on startup
On startup the server SHALL mark every job still `queued` or `running` as `failed` with the error `interrupted`, so a sync cut short by a restart does not block new ones.

#### Scenario: Restart during a sync
- **WHEN** the server stops while sync job 3 is running and is started again
- **THEN** job 3 has status `failed` and error `interrupted`, and `POST /sync` starts a new job
