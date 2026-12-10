CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
 venue TEXT NOT NULL, city TEXT NOT NULL, date TEXT NOT NULL,
 setting TEXT NOT NULL CHECK(setting IN ('Indoor','Outdoor')),
 latitude REAL NOT NULL, longitude REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS seats (
 event_id INTEGER NOT NULL REFERENCES events(id), seat_number INTEGER NOT NULL,
 PRIMARY KEY(event_id,seat_number)
);
CREATE TABLE IF NOT EXISTS bookings (
 reference TEXT PRIMARY KEY, token_hash TEXT NOT NULL, event_id INTEGER NOT NULL,
 seat_number INTEGER NOT NULL, attendee_name TEXT NOT NULL, cancelled_at TEXT,
 FOREIGN KEY(event_id,seat_number) REFERENCES seats(event_id,seat_number)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_seat ON bookings(event_id,seat_number)
 WHERE cancelled_at IS NULL;
CREATE TABLE IF NOT EXISTS accounts (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','user'))
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event_images (
 event_id INTEGER NOT NULL REFERENCES events(id), position INTEGER NOT NULL, image BLOB NOT NULL,
 PRIMARY KEY(event_id,position)
);
