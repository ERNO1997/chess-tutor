# local-server Specification

## Purpose
Provides the local-only HTTP server that the chess-tutor web UI and API run on, and the `chess-tutor` command line that starts it and prepares the database.

## Requirements

### Requirement: Local-only binding
The server SHALL listen on `127.0.0.1` only, on port 8000 by default, with the port overridable by a `--port` option.

#### Scenario: Default bind address
- **WHEN** `chess-tutor serve` starts with no options
- **THEN** the server accepts connections on `127.0.0.1:8000` and not on other interfaces

#### Scenario: Custom port
- **WHEN** `chess-tutor serve --port 8123` starts
- **THEN** the server accepts connections on `127.0.0.1:8123`

### Requirement: Health endpoint
The server SHALL answer `GET /health` with status 200 and a JSON body reporting `status`, the database schema version, and whether the configured Stockfish path points to an existing file.

#### Scenario: Healthy server
- **WHEN** a client sends `GET /health` to a running server with a migrated database
- **THEN** the response is 200 with JSON containing `"status": "ok"`, the current `schema_version`, and `stockfish_found` as `true` or `false`

#### Scenario: Missing Stockfish does not fail health
- **WHEN** the configured Stockfish path is empty or does not exist
- **THEN** `GET /health` still returns 200 with `stockfish_found` set to `false`

### Requirement: Database ready on startup
The server SHALL apply pending migrations before it starts accepting requests.

#### Scenario: Serve on a new database
- **WHEN** `chess-tutor serve` starts and the database file does not exist
- **THEN** the database is created and migrated before the first request is answered

### Requirement: Placeholder web page
The server SHALL serve a static placeholder page at `/` that identifies the app as chess-tutor.

#### Scenario: Root page
- **WHEN** a browser requests `GET /`
- **THEN** the response is 200 with an HTML page whose title contains `chess-tutor`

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
