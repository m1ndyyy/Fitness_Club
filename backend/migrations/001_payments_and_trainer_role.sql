USE FitnessClub;
GO

IF EXISTS (
    SELECT 1
    FROM sys.check_constraints
    WHERE name = N'CK_USERS_role'
      AND parent_object_id = OBJECT_ID(N'dbo.USERS')
)
    ALTER TABLE dbo.USERS DROP CONSTRAINT CK_USERS_role;
GO

ALTER TABLE dbo.USERS
    ADD CONSTRAINT CK_USERS_role
    CHECK (role IN ('client', 'trainer', 'manager', 'admin'));
GO

IF OBJECT_ID(N'dbo.PAYMENT', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PAYMENT (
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
        FOREIGN KEY (user_id) REFERENCES dbo.USERS(user_id),
        FOREIGN KEY (client_membership_id)
            REFERENCES dbo.CLIENT_MEMBERSHIP(client_membership_id)
    );
END;
GO
