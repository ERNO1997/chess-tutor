# Spec Delta

## MODIFIED Requirements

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
