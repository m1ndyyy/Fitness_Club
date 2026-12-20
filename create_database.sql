CREATE DATABASE FitnessClub;
GO
USE FitnessClub;
GO

CREATE TABLE USERS (
    user_id       INT IDENTITY(1,1) PRIMARY KEY,
    login         NVARCHAR(50)  NOT NULL UNIQUE,
    full_name     NVARCHAR(100) NOT NULL,
    email         NVARCHAR(150) NOT NULL UNIQUE,
    password_hash NVARCHAR(255) NOT NULL,
    phone         NVARCHAR(30)  NOT NULL,
    role          NVARCHAR(20)  NOT NULL
        CONSTRAINT CK_USERS_role CHECK (role IN ('client','trainer','manager','admin')),
    created_at    DATE NOT NULL
);

CREATE TABLE MEMBERSHIP (
    membership_id INT IDENTITY(1,1) PRIMARY KEY,
    name          NVARCHAR(100) NOT NULL UNIQUE,
    price         DECIMAL(10,2) NOT NULL,
    visit_count   INT NOT NULL,
    duration_days INT NOT NULL
);

CREATE TABLE CLIENT_MEMBERSHIP (
    client_membership_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id          INT NOT NULL,
    membership_id    INT NOT NULL,
    start_date       DATE NOT NULL,
    end_date         DATE NOT NULL,
    remaining_visits INT NOT NULL,
    status           NVARCHAR(20) NOT NULL
        CONSTRAINT CK_CM_status CHECK (status IN ('active','expired')),
    FOREIGN KEY (user_id)       REFERENCES USERS(user_id),
    FOREIGN KEY (membership_id) REFERENCES MEMBERSHIP(membership_id)
);

CREATE TABLE PAYMENT (
    payment_id           INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL,
    client_membership_id INT NOT NULL,
    amount               DECIMAL(10,2) NOT NULL,
    payment_date         DATETIME NOT NULL DEFAULT GETDATE(),
    method               NVARCHAR(20) NOT NULL
        CONSTRAINT CK_PAYMENT_method CHECK (method IN ('cash','card','transfer')),
    status               NVARCHAR(20) NOT NULL
        CONSTRAINT CK_PAYMENT_status CHECK (status IN ('paid','refunded')),
    reference            NVARCHAR(200) NULL,
    CONSTRAINT CK_PAYMENT_amount CHECK (amount >= 0),
    FOREIGN KEY (user_id) REFERENCES USERS(user_id),
    FOREIGN KEY (client_membership_id) REFERENCES CLIENT_MEMBERSHIP(client_membership_id)
);

CREATE TABLE SCHEDULE (
    schedule_id INT IDENTITY(1,1) PRIMARY KEY,
    name        NVARCHAR(100) NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT GETDATE()
);

CREATE TABLE TRAINER (
    trainer_id       INT IDENTITY(1,1) PRIMARY KEY,
    user_id          INT NOT NULL UNIQUE,
    specialization   NVARCHAR(150) NOT NULL,
    experience_years INT NULL,
    FOREIGN KEY (user_id) REFERENCES USERS(user_id)
);

CREATE TABLE HALL (
    hall_id     INT IDENTITY(1,1) PRIMARY KEY,
    name        NVARCHAR(100) NOT NULL UNIQUE,
    capacity    INT NOT NULL,
    description NVARCHAR(MAX) NULL
);

CREATE TABLE CLASS_TYPE (
    type_id     INT IDENTITY(1,1) PRIMARY KEY,
    name        NVARCHAR(100) NOT NULL UNIQUE,
    description NVARCHAR(MAX) NULL
);

CREATE TABLE CLASS_SESSION (
    session_id   INT IDENTITY(1,1) PRIMARY KEY,
    schedule_id  INT NOT NULL,
    trainer_id   INT NOT NULL,
    hall_id      INT NOT NULL,
    type_id      INT NOT NULL,
    title        NVARCHAR(120) NOT NULL,
    description  NVARCHAR(MAX) NULL,
    photo_url    NVARCHAR(300) NULL,
    start_at     DATETIME NOT NULL,
    duration_min INT NOT NULL,
    FOREIGN KEY (schedule_id) REFERENCES SCHEDULE(schedule_id),
    FOREIGN KEY (trainer_id)  REFERENCES TRAINER(trainer_id),
    FOREIGN KEY (hall_id)     REFERENCES HALL(hall_id),
    FOREIGN KEY (type_id)     REFERENCES CLASS_TYPE(type_id)
);

CREATE TABLE BOOKING (
    booking_id           INT IDENTITY(1,1) PRIMARY KEY,
    user_id              INT NOT NULL,
    session_id           INT NOT NULL,
    client_membership_id INT NOT NULL,
    booking_date         DATETIME NOT NULL,
    status               NVARCHAR(20) NOT NULL
        CONSTRAINT CK_BOOKING_status CHECK (status IN ('confirmed','cancelled')),
    attendance           NVARCHAR(20) NOT NULL
        CONSTRAINT CK_BOOKING_att CHECK (attendance IN ('pending','attended','no_show','not_applicable')),
    marked_by            INT NULL,
    FOREIGN KEY (user_id)              REFERENCES USERS(user_id),
    FOREIGN KEY (session_id)           REFERENCES CLASS_SESSION(session_id),
    FOREIGN KEY (client_membership_id) REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
    FOREIGN KEY (marked_by)            REFERENCES USERS(user_id),
    CONSTRAINT UQ_BOOKING UNIQUE (user_id, session_id)
);

CREATE TABLE REVIEW (
    review_id  INT IDENTITY(1,1) PRIMARY KEY,
    booking_id INT NOT NULL UNIQUE,
    rating     INT NOT NULL
        CONSTRAINT CK_REVIEW_rating CHECK (rating BETWEEN 1 AND 5),
    comment    NVARCHAR(MAX) NULL,
    created_at DATETIME NOT NULL,
    FOREIGN KEY (booking_id) REFERENCES BOOKING(booking_id)
);
GO

CREATE TABLE stg_Users (
    login NVARCHAR(500), email NVARCHAR(500), password_hash NVARCHAR(500),
    full_name NVARCHAR(500), phone NVARCHAR(500), role NVARCHAR(500),
    reg_date NVARCHAR(500), trainer_info NVARCHAR(500),
    membership_info NVARCHAR(500), membership_status NVARCHAR(500)
);
CREATE TABLE stg_Schedule (
    class_id NVARCHAR(500), title NVARCHAR(500), class_type NVARCHAR(500),
    description NVARCHAR(MAX), trainer NVARCHAR(500), trainer_spec NVARCHAR(500),
    hall NVARCHAR(500), hall_capacity NVARCHAR(500), booked NVARCHAR(500),
    free_places NVARCHAR(500), start_at NVARCHAR(500), duration NVARCHAR(500),
    photo_url NVARCHAR(500), avg_rating NVARCHAR(500)
);
CREATE TABLE stg_Bookings (
    booking_id NVARCHAR(500), client NVARCHAR(500), email NVARCHAR(500),
    title NVARCHAR(500), trainer NVARCHAR(500), hall NVARCHAR(500),
    start_at NVARCHAR(500), membership NVARCHAR(500), charged NVARCHAR(500),
    status NVARCHAR(500), attendance NVARCHAR(500), marked_by NVARCHAR(500),
    created_at NVARCHAR(500)
);
CREATE TABLE stg_Reviews (
    review_id NVARCHAR(500), title NVARCHAR(500), class_type NVARCHAR(500),
    trainer NVARCHAR(500), hall NVARCHAR(500), author_login NVARCHAR(500),
    author_name NVARCHAR(500), rating NVARCHAR(500), review_text NVARCHAR(MAX),
    review_date NVARCHAR(500)
);