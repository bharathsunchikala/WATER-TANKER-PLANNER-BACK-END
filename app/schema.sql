-- The tables. Running this file again changes nothing that is already there.

CREATE TABLE IF NOT EXISTS buildings (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE, -- the random part of the residents' private link
    name text NOT NULL, -- only for the committee, never on a public page (S8)
    label text NOT NULL, -- what the public may read, like "real building" (A1)
    full_litres double precision NOT NULL CHECK (full_litres BETWEEN 500 AND 1000000),
    full_depth_ft double precision NOT NULL CHECK (full_depth_ft BETWEEN 1 AND 50),
    pump_limit_share double precision NOT NULL DEFAULT 0.10 CHECK (pump_limit_share BETWEEN 0 AND 0.9),
    flats integer NOT NULL CHECK (flats > 0),
    board_price_5000 double precision NOT NULL DEFAULT 500, -- in rupees (C1)
    board_price_10000 double precision NOT NULL DEFAULT 1000,
    private_price_5000 double precision, -- empty until the committee types it (C2)
    private_price_10000 double precision,
    login text UNIQUE,
    password_hash text -- never the password itself (S7)
);

-- Who is logged in. Only a hash of the cookie is kept, so a copy of the database opens nothing.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash text PRIMARY KEY,
    building_id integer NOT NULL REFERENCES buildings ON DELETE CASCADE,
    ends_at timestamptz NOT NULL
);

-- The confirmed messages. Levels are kept in feet, so a better measured sump size also corrects old levels.
CREATE TABLE IF NOT EXISTS events (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    building_id integer NOT NULL REFERENCES buildings ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('level', 'finished', 'booked', 'arrived', 'tap')),
    time timestamptz NOT NULL,
    feet double precision,
    litres double precision,
    private boolean NOT NULL DEFAULT false, -- a tanker that is not from the water board (C4)
    CHECK (CASE WHEN kind = 'level' THEN feet IS NOT NULL AND feet >= 0 ELSE feet IS NULL END),
    CHECK (CASE WHEN kind = 'arrived' THEN litres IS NOT NULL AND litres > 0 ELSE litres IS NULL END)
);

CREATE INDEX IF NOT EXISTS events_of_a_building ON events (building_id, time);

-- The building's list. No phone numbers: WhatsApp people are known by Meta's user ID (W3).
CREATE TABLE IF NOT EXISTS people (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    building_id integer NOT NULL REFERENCES buildings ON DELETE CASCADE,
    name text NOT NULL,
    role text NOT NULL CHECK (role IN ('watchman', 'committee')),
    language text NOT NULL CHECK (language IN ('en', 'te', 'hi')),
    email text, -- for alerts to the committee
    join_code text UNIQUE, -- empty after the person has joined
    whatsapp_id text UNIQUE, -- empty until the person has joined
    waiting jsonb, -- the understood message that waits for a "yes" (M3), never the text
    last_message_at timestamptz -- free replies are allowed for 24 hours after this (W5)
);

-- W4: a WhatsApp message that arrives twice is counted once.
-- Meta's IDs contain the phone number, so only a hash of the ID is kept.
CREATE TABLE IF NOT EXISTS seen_messages (
    id_hash text PRIMARY KEY,
    seen_at timestamptz NOT NULL DEFAULT now()
);

-- A2: the forecast that was made at each real reading. Rows are only added, never changed.
CREATE TABLE IF NOT EXISTS forecasts (
    building_id integer NOT NULL REFERENCES buildings ON DELETE CASCADE,
    time timestamptz NOT NULL,
    litres double precision NOT NULL,
    typical_use double precision NOT NULL,
    last_day_use double precision NOT NULL,
    replayed boolean NOT NULL, -- true for readings that were noted on paper first (A8)
    PRIMARY KEY (building_id, time)
);

-- W6: the alerts that were sent
CREATE TABLE IF NOT EXISTS alerts (
    building_id integer NOT NULL REFERENCES buildings ON DELETE CASCADE,
    time timestamptz NOT NULL,
    litres double precision NOT NULL, -- the last reading at that time
    settled boolean NOT NULL DEFAULT false -- true after a booking or enough water: the next alert can come
);

-- W7: emails to the owner that must not be sent again
CREATE TABLE IF NOT EXISTS notices (
    name text PRIMARY KEY
);
