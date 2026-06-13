-- Schema + seed data for the MCP demo database.
CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    email           TEXT NOT NULL UNIQUE,
    full_name       TEXT NOT NULL,
    hashed_password TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO users (email, full_name, hashed_password) VALUES
    ('ada@example.com',   'Ada Lovelace',   'hashed::secret1'),
    ('alan@example.com',  'Alan Turing',    'hashed::secret2'),
    ('grace@example.com', 'Grace Hopper',   'hashed::secret3'),
    ('linus@example.com', 'Linus Torvalds', 'hashed::secret4')
ON CONFLICT (email) DO NOTHING;
