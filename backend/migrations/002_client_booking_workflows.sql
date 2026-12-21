USE FitnessClub;
GO

IF OBJECT_ID(N'dbo.BOOKING_WORKFLOW', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.BOOKING_WORKFLOW (
        booking_id INT NOT NULL PRIMARY KEY
            CONSTRAINT FK_BOOKING_WORKFLOW_BOOKING REFERENCES dbo.BOOKING(booking_id),
        status NVARCHAR(30) NOT NULL
            CONSTRAINT CK_BOOKING_WORKFLOW_status CHECK
                (status IN ('pending','confirmed','reschedule_offered','rejected','cancelled','completed','no_show')),
        reason NVARCHAR(500) NULL,
        original_session_id INT NULL
            CONSTRAINT FK_BOOKING_WORKFLOW_SESSION REFERENCES dbo.CLASS_SESSION(session_id),
        proposed_session_id INT NULL
            CONSTRAINT FK_BOOKING_WORKFLOW_PROPOSED_SESSION REFERENCES dbo.CLASS_SESSION(session_id),
        previous_status NVARCHAR(30) NULL,
        updated_at DATETIME2 NOT NULL
    );
END;
GO

IF COL_LENGTH(N'dbo.BOOKING_WORKFLOW', N'proposed_session_id') IS NULL
BEGIN
    ALTER TABLE dbo.BOOKING_WORKFLOW
        ADD proposed_session_id INT NULL
            CONSTRAINT FK_BOOKING_WORKFLOW_PROPOSED_SESSION
            REFERENCES dbo.CLASS_SESSION(session_id);
END;
GO

IF COL_LENGTH(N'dbo.HALL', N'is_available') IS NULL
BEGIN
    ALTER TABLE dbo.HALL
        ADD is_available BIT NOT NULL
            CONSTRAINT DF_HALL_is_available DEFAULT 1;
END;
GO

IF COL_LENGTH(N'dbo.HALL', N'unavailable_reason') IS NULL
    ALTER TABLE dbo.HALL ADD unavailable_reason NVARCHAR(500) NULL;
GO

IF OBJECT_ID(N'dbo.BOOKING_HISTORY', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.BOOKING_HISTORY (
        event_id INT IDENTITY(1,1) PRIMARY KEY,
        booking_id INT NOT NULL
            CONSTRAINT FK_BOOKING_HISTORY_BOOKING REFERENCES dbo.BOOKING(booking_id),
        actor_id INT NULL
            CONSTRAINT FK_BOOKING_HISTORY_ACTOR REFERENCES dbo.USERS(user_id),
        old_status NVARCHAR(30) NULL,
        new_status NVARCHAR(30) NOT NULL,
        details NVARCHAR(500) NULL,
        created_at DATETIME2 NOT NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.MEMBERSHIP_REQUEST', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.MEMBERSHIP_REQUEST (
        request_id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL
            CONSTRAINT FK_MEMBERSHIP_REQUEST_USER REFERENCES dbo.USERS(user_id),
        membership_id INT NOT NULL
            CONSTRAINT FK_MEMBERSHIP_REQUEST_PLAN REFERENCES dbo.MEMBERSHIP(membership_id),
        status NVARCHAR(20) NOT NULL
            CONSTRAINT CK_MEMBERSHIP_REQUEST_status CHECK (status IN ('pending','approved','rejected')),
        reason NVARCHAR(500) NULL,
        client_membership_id INT NULL
            CONSTRAINT FK_MEMBERSHIP_REQUEST_CARD REFERENCES dbo.CLIENT_MEMBERSHIP(client_membership_id),
        created_at DATETIME2 NOT NULL,
        updated_at DATETIME2 NOT NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.NOTIFICATION', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.NOTIFICATION (
        notification_id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL
            CONSTRAINT FK_NOTIFICATION_USER REFERENCES dbo.USERS(user_id),
        category NVARCHAR(30) NOT NULL,
        title NVARCHAR(150) NOT NULL,
        message NVARCHAR(500) NOT NULL,
        booking_id INT NULL
            CONSTRAINT FK_NOTIFICATION_BOOKING REFERENCES dbo.BOOKING(booking_id),
        membership_request_id INT NULL
            CONSTRAINT FK_NOTIFICATION_MEMBERSHIP_REQUEST
                REFERENCES dbo.MEMBERSHIP_REQUEST(request_id),
        created_at DATETIME2 NOT NULL,
        read_at DATETIME2 NULL,
        dedupe_key NVARCHAR(200) NULL
    );
END;
GO

IF COL_LENGTH(N'dbo.NOTIFICATION', N'dedupe_key') IS NULL
    ALTER TABLE dbo.NOTIFICATION ADD dedupe_key NVARCHAR(200) NULL;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_BOOKING_WORKFLOW_STATUS'
      AND object_id = OBJECT_ID(N'dbo.BOOKING_WORKFLOW')
)
    CREATE INDEX IX_BOOKING_WORKFLOW_STATUS
        ON dbo.BOOKING_WORKFLOW(status, updated_at);
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_MEMBERSHIP_REQUEST_STATUS'
      AND object_id = OBJECT_ID(N'dbo.MEMBERSHIP_REQUEST')
)
    CREATE INDEX IX_MEMBERSHIP_REQUEST_STATUS
        ON dbo.MEMBERSHIP_REQUEST(status, created_at);
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_NOTIFICATION_USER_READ'
      AND object_id = OBJECT_ID(N'dbo.NOTIFICATION')
)
    CREATE INDEX IX_NOTIFICATION_USER_READ
        ON dbo.NOTIFICATION(user_id, read_at, created_at);
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_NOTIFICATION_DEDUPE'
      AND object_id = OBJECT_ID(N'dbo.NOTIFICATION')
)
    CREATE UNIQUE INDEX UX_NOTIFICATION_DEDUPE
        ON dbo.NOTIFICATION(dedupe_key)
        WHERE dedupe_key IS NOT NULL;
GO
