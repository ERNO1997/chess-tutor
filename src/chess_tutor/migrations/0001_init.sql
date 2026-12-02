CREATE TABLE games (
    id TEXT PRIMARY KEY,
    url TEXT,
    time_class TEXT,
    time_control TEXT,
    white TEXT,
    black TEXT,
    result TEXT,
    end_time INTEGER,
    pgn TEXT,
    imported_at TEXT
);

CREATE TABLE moves (
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER NOT NULL,
    san TEXT,
    fen_before TEXT,
    clock_ms INTEGER,
    PRIMARY KEY (game_id, ply)
);

CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER,
    tag TEXT NOT NULL
);

CREATE TABLE puzzles (
    id INTEGER PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER,
    fen TEXT,
    solution TEXT,
    created_at TEXT
);

CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER,
    body TEXT,
    created_at TEXT
);

CREATE TABLE jobs (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    payload TEXT,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'done', 'failed')),
    error TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE cache (
    key TEXT PRIMARY KEY,
    value TEXT,
    expires_at INTEGER
);
