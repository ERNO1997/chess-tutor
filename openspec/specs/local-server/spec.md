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
The system SHALL install a `chess-tutor` command with the subcommands `serve` and `init-db`, and SHALL print usage and exit non-zero for an unknown subcommand.

#### Scenario: Initialize database from the CLI
- **WHEN** a user runs `chess-tutor init-db`
- **THEN** the database is created and migrated, the command prints the schema version, and exits 0

#### Scenario: Unknown subcommand
- **WHEN** a user runs `chess-tutor frobnicate`
- **THEN** usage is printed and the command exits with a non-zero status
