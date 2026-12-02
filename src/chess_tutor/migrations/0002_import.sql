ALTER TABLE games ADD COLUMN color TEXT;
ALTER TABLE games ADD COLUMN my_rating INTEGER;
ALTER TABLE games ADD COLUMN opp_rating INTEGER;
ALTER TABLE games ADD COLUMN opening_eco TEXT;
ALTER TABLE games ADD COLUMN played_at TEXT;

ALTER TABLE moves ADD COLUMN eval_before_cp INTEGER;
ALTER TABLE moves ADD COLUMN eval_after_cp INTEGER;
ALTER TABLE moves ADD COLUMN best_move TEXT;
ALTER TABLE moves ADD COLUMN class TEXT;
ALTER TABLE moves ADD COLUMN phase TEXT;
ALTER TABLE moves ADD COLUMN gap_to_2nd_cp INTEGER;
ALTER TABLE moves ADD COLUMN time_spent_ms INTEGER;

ALTER TABLE jobs ADD COLUMN progress TEXT;

CREATE TABLE archives (
    url TEXT PRIMARY KEY,
    year_month TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    game_count INTEGER NOT NULL
);

CREATE INDEX idx_games_played_at ON games(played_at);
