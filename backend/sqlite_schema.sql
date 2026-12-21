CREATE TABLE IF NOT EXISTS USERS (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    phone TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('client', 'trainer', 'manager', 'admin')),
    created_at DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS MEMBERSHIP (
    membership_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    price NUMERIC(10, 2) NOT NULL,
    visit_count INTEGER NOT NULL,
    duration_days INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS CLIENT_MEMBERSHIP (
    client_membership_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES USERS(user_id),
    membership_id INTEGER NOT NULL REFERENCES MEMBERSHIP(membership_id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    remaining_visits INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'expired'))
);

CREATE TABLE IF NOT EXISTS PAYMENT (
    payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES USERS(user_id),
    client_membership_id INTEGER NOT NULL REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
    amount NUMERIC(10, 2) NOT NULL CHECK (amount >= 0),
    payment_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    method TEXT NOT NULL CHECK (method IN ('cash', 'card', 'transfer')),
    status TEXT NOT NULL CHECK (status IN ('paid', 'refunded')),
    reference TEXT
);

CREATE TABLE IF NOT EXISTS SCHEDULE (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS TRAINER (
    trainer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES USERS(user_id),
    specialization TEXT NOT NULL,
    experience_years INTEGER
);

CREATE TABLE IF NOT EXISTS HALL (
    hall_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    capacity INTEGER NOT NULL,
    description TEXT,
    is_available BOOLEAN NOT NULL DEFAULT 1,
    unavailable_reason TEXT
);

CREATE TABLE IF NOT EXISTS CLASS_TYPE (
    type_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS CLASS_SESSION (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id INTEGER NOT NULL REFERENCES SCHEDULE(schedule_id),
    trainer_id INTEGER NOT NULL REFERENCES TRAINER(trainer_id),
    hall_id INTEGER NOT NULL REFERENCES HALL(hall_id),
    type_id INTEGER NOT NULL REFERENCES CLASS_TYPE(type_id),
    title TEXT NOT NULL,
    description TEXT,
    photo_url TEXT,
    start_at DATETIME NOT NULL,
    duration_min INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS BOOKING (
    booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES USERS(user_id),
    session_id INTEGER NOT NULL REFERENCES CLASS_SESSION(session_id),
    client_membership_id INTEGER NOT NULL REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
    booking_date DATETIME NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('confirmed', 'cancelled')),
    attendance TEXT NOT NULL CHECK (attendance IN ('pending', 'attended', 'no_show', 'not_applicable')),
    marked_by INTEGER REFERENCES USERS(user_id),
    UNIQUE (user_id, session_id)
);

CREATE TABLE IF NOT EXISTS REVIEW (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES BOOKING(booking_id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS BOOKING_WORKFLOW (
    booking_id INTEGER PRIMARY KEY REFERENCES BOOKING(booking_id),
    status TEXT NOT NULL CHECK (status IN (
        'pending', 'confirmed', 'reschedule_offered', 'rejected', 'cancelled',
        'completed', 'no_show'
    )),
    reason TEXT,
    original_session_id INTEGER REFERENCES CLASS_SESSION(session_id),
    proposed_session_id INTEGER REFERENCES CLASS_SESSION(session_id),
    previous_status TEXT,
    updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS BOOKING_HISTORY (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL REFERENCES BOOKING(booking_id),
    actor_id INTEGER REFERENCES USERS(user_id),
    old_status TEXT,
    new_status TEXT NOT NULL,
    details TEXT,
    created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS MEMBERSHIP_REQUEST (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES USERS(user_id),
    membership_id INTEGER NOT NULL REFERENCES MEMBERSHIP(membership_id),
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    reason TEXT,
    client_membership_id INTEGER REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS NOTIFICATION (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES USERS(user_id),
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    booking_id INTEGER REFERENCES BOOKING(booking_id),
    membership_request_id INTEGER REFERENCES MEMBERSHIP_REQUEST(request_id),
    created_at DATETIME NOT NULL,
    read_at DATETIME,
    dedupe_key TEXT
);

CREATE INDEX IF NOT EXISTS IX_CLIENT_MEMBERSHIP_USER ON CLIENT_MEMBERSHIP(user_id);
CREATE INDEX IF NOT EXISTS IX_BOOKING_SESSION_STATUS ON BOOKING(session_id, status);
CREATE INDEX IF NOT EXISTS IX_BOOKING_USER ON BOOKING(user_id);
CREATE INDEX IF NOT EXISTS IX_CLASS_SESSION_START ON CLASS_SESSION(start_at);
CREATE INDEX IF NOT EXISTS IX_BOOKING_WORKFLOW_STATUS ON BOOKING_WORKFLOW(status, updated_at);
CREATE INDEX IF NOT EXISTS IX_MEMBERSHIP_REQUEST_STATUS ON MEMBERSHIP_REQUEST(status, created_at);
CREATE INDEX IF NOT EXISTS IX_NOTIFICATION_USER_READ ON NOTIFICATION(user_id, read_at, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS UX_NOTIFICATION_DEDUPE ON NOTIFICATION(dedupe_key);
