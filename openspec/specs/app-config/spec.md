# app-config Specification

## Purpose
Defines how chess-tutor resolves its settings (Chess.com username, Stockfish path, database path) so every command and the server use the same values without code changes.

## Requirements

### Requirement: Settings sources and precedence
The system SHALL resolve each setting from, in order of precedence: an environment variable (`CHESS_TUTOR_USERNAME`, `CHESS_TUTOR_STOCKFISH`, `CHESS_TUTOR_DB`, `CHESS_TUTOR_CONTACT`), then the `config.toml` file in the working directory, then a built-in default.

#### Scenario: Environment variable overrides the file
- **WHEN** `config.toml` sets `username = "alice"` and `CHESS_TUTOR_USERNAME=bob` is set
- **THEN** the resolved username is `bob`

#### Scenario: File value used when no environment variable
- **WHEN** `config.toml` sets `stockfish_path = "/opt/sf"` and `CHESS_TUTOR_STOCKFISH` is unset
- **THEN** the resolved Stockfish path is `/opt/sf`

#### Scenario: No config file present
- **WHEN** there is no `config.toml` and no environment variables are set
- **THEN** settings load without error, the database path defaults to `chess-tutor.sqlite` in the working directory, and username, Stockfish path and contact are empty

#### Scenario: Contact from the environment
- **WHEN** `config.toml` sets `contact = "a@example.com"` and `CHESS_TUTOR_CONTACT=b@example.com` is set
- **THEN** the resolved contact is `b@example.com`

### Requirement: Invalid config file is reported
The system MUST fail with an error naming `config.toml` when the file exists but is not valid TOML, and MUST NOT silently fall back to defaults.

#### Scenario: Malformed TOML
- **WHEN** `config.toml` contains invalid TOML and a command starts
- **THEN** the command exits with a non-zero status and an error message naming `config.toml`

### Requirement: Committed example configuration
The repository SHALL contain a `config.example.toml` listing every setting with a comment, and SHALL ignore `config.toml` in version control.

#### Scenario: Example file documents every setting
- **WHEN** a developer copies `config.example.toml` to `config.toml` and fills in values
- **THEN** every setting the system reads is present in the copied file

#### Scenario: Personal config is not committed
- **WHEN** `git status` runs with a `config.toml` in the working directory
- **THEN** `config.toml` is not listed as untracked
