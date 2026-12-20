USE FitnessClub;
GO

CREATE OR ALTER VIEW v_stg_memberships AS
SELECT u.login,
       LTRIM(RTRIM(LEFT(u.membership_info, a.p1 - 1)))                              AS name,
       CAST(SUBSTRING(u.membership_info, a.p1 + 3, b.p2 - a.p1 - 3) AS INT)         AS total_visits,
       CAST(SUBSTRING(u.membership_info, b.p2 + 3, c.p3 - b.p2 - 3) AS INT)         AS remaining,
       CAST(SUBSTRING(u.membership_info, c.p3 + 3, d.p4 - c.p3 - 3) AS DECIMAL(10,2)) AS price,
       CAST(LTRIM(RTRIM(SUBSTRING(u.membership_info, d.p4 + 3, 20))) AS DATE)       AS end_date,
       u.membership_status
FROM stg_Users u
CROSS APPLY (SELECT CHARINDEX(N' - ', u.membership_info)            AS p1) a
CROSS APPLY (SELECT CHARINDEX(N' - ', u.membership_info, a.p1 + 3) AS p2) b
CROSS APPLY (SELECT CHARINDEX(N' - ', u.membership_info, b.p2 + 3) AS p3) c
CROSS APPLY (SELECT CHARINDEX(N' - ', u.membership_info, c.p3 + 3) AS p4) d
WHERE u.membership_info IS NOT NULL;
GO

INSERT INTO HALL (name, capacity, description)
SELECT s.name, s.capacity, s.description
FROM (
    SELECT DISTINCT
           LTRIM(RTRIM(LEFT(hall, CHARINDEX(N' - ', hall) - 1)))          AS name,
           CAST(CAST(hall_capacity AS FLOAT) AS INT)                      AS capacity,
           LTRIM(RTRIM(SUBSTRING(hall, CHARINDEX(N' - ', hall) + 3, 200))) AS description
    FROM stg_Schedule
    WHERE hall IS NOT NULL
) s
WHERE NOT EXISTS (SELECT 1 FROM HALL h WHERE h.name = s.name);

INSERT INTO CLASS_TYPE (name)
SELECT t.name
FROM (
    SELECT LTRIM(RTRIM(class_type)) AS name FROM stg_Schedule WHERE class_type IS NOT NULL
    UNION
    SELECT LTRIM(RTRIM(class_type))         FROM stg_Reviews  WHERE class_type IS NOT NULL
) t
WHERE NOT EXISTS (SELECT 1 FROM CLASS_TYPE c WHERE c.name = t.name);

INSERT INTO MEMBERSHIP (name, price, visit_count, duration_days)
SELECT DISTINCT v.name, v.price, v.total_visits, 90   
FROM v_stg_memberships v
WHERE NOT EXISTS (SELECT 1 FROM MEMBERSHIP m WHERE m.name = v.name);

IF NOT EXISTS (SELECT 1 FROM SCHEDULE)
    INSERT INTO SCHEDULE (name) VALUES (N'Расписание клуба');

INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at)
SELECT s.login, s.full_name, s.email, s.password_hash, s.phone,
       CASE s.role
            WHEN N'авторизованный клиент' THEN 'client'
            WHEN N'тренер'                 THEN 'trainer'
            WHEN N'менеджер'              THEN 'manager'
            WHEN N'администратор'         THEN 'admin'
       END,
       CAST(s.reg_date AS DATE)
FROM stg_Users s
WHERE s.login IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM USERS u WHERE u.login = s.login);

UPDATE u
SET role = 'trainer'
FROM USERS u
JOIN stg_Users s ON s.login = u.login
WHERE s.trainer_info IS NOT NULL
  AND u.role = 'client';

INSERT INTO TRAINER (user_id, specialization, experience_years)
SELECT u.user_id,
       LTRIM(RTRIM(LEFT(s.trainer_info, x.p - 1))),
       CAST(LEFT(y.rest, CHARINDEX(N' ', y.rest + N' ') - 1) AS INT)
FROM stg_Users s
JOIN USERS u ON u.login = s.login
CROSS APPLY (SELECT CHARINDEX(N' / ', s.trainer_info) AS p) x
CROSS APPLY (SELECT LTRIM(SUBSTRING(s.trainer_info, x.p + 3, 50)) AS rest) y
WHERE s.trainer_info IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM TRAINER t WHERE t.user_id = u.user_id);

INSERT INTO CLIENT_MEMBERSHIP (user_id, membership_id, start_date, end_date, remaining_visits, status)
SELECT u.user_id, m.membership_id,
       DATEADD(DAY, -m.duration_days, v.end_date),
       v.end_date,
       v.remaining,
       CASE v.membership_status WHEN N'Активен' THEN 'active' WHEN N'Истёк' THEN 'expired' END
FROM v_stg_memberships v
JOIN USERS u      ON u.login = v.login
JOIN MEMBERSHIP m ON m.name  = v.name
WHERE NOT EXISTS (SELECT 1 FROM CLIENT_MEMBERSHIP cm
                  WHERE cm.user_id = u.user_id AND cm.membership_id = m.membership_id);
GO

INSERT INTO CLASS_SESSION
    (schedule_id, trainer_id, hall_id, type_id, title, description, photo_url, start_at, duration_min)
SELECT (SELECT TOP 1 schedule_id FROM SCHEDULE),
       t.trainer_id,
       h.hall_id,
       ct.type_id,
       LTRIM(RTRIM(s.title)),
       s.description,
       s.photo_url,
       CONVERT(DATETIME, s.start_at, 120),
       CAST(CAST(s.duration AS FLOAT) AS INT)
FROM stg_Schedule s
CROSS APPLY (SELECT LEFT(s.trainer, CHARINDEX(N' (', s.trainer) - 1)        AS trainer_login) tl
CROSS APPLY (SELECT LEFT(s.hall, CHARINDEX(N' - ', s.hall) - 1)             AS hall_name)     hn
JOIN USERS      u  ON u.login = tl.trainer_login
JOIN TRAINER    t  ON t.user_id = u.user_id
JOIN HALL       h  ON h.name = hn.hall_name
JOIN CLASS_TYPE ct ON ct.name = LTRIM(RTRIM(s.class_type))
WHERE s.title IS NOT NULL
  AND s.start_at IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM CLASS_SESSION cs
                  WHERE cs.title = LTRIM(RTRIM(s.title))
                    AND cs.start_at = CONVERT(DATETIME, s.start_at, 120)
                    AND cs.hall_id = h.hall_id);
INSERT INTO BOOKING
    (user_id, session_id, client_membership_id, booking_date, status, attendance, marked_by)
SELECT u.user_id,
       cs.session_id,
       cm.client_membership_id,
       CONVERT(DATETIME, b.created_at, 120),
       CASE b.status
            WHEN N'Подтверждена' THEN 'confirmed'
            WHEN N'Отменена'     THEN 'cancelled'
       END,
       CASE b.attendance
            WHEN N'Посетил'          THEN 'attended'
            WHEN N'Неявка'           THEN 'no_show'
            WHEN N'Ожидает занятия'  THEN 'pending'
            WHEN N'Не применимо'     THEN 'not_applicable'
       END,
       mgr.user_id
FROM stg_Bookings b
CROSS APPLY (SELECT LEFT(b.client, CHARINDEX(N' (', b.client) - 1)                AS client_login)   cl
CROSS APPLY (SELECT LEFT(b.membership, CHARINDEX(N' (ост', b.membership) - 1)     AS membership_name) mn
JOIN USERS            u   ON u.login = cl.client_login
JOIN HALL             h   ON h.name = LTRIM(RTRIM(b.hall))
JOIN CLASS_SESSION    cs  ON cs.title = LTRIM(RTRIM(b.title))
                         AND cs.start_at = CONVERT(DATETIME, b.start_at, 120)
                         AND cs.hall_id = h.hall_id
JOIN MEMBERSHIP       m   ON m.name = LTRIM(RTRIM(mn.membership_name))
JOIN CLIENT_MEMBERSHIP cm ON cm.user_id = u.user_id AND cm.membership_id = m.membership_id
LEFT JOIN USERS       mgr ON mgr.login = b.marked_by
WHERE b.booking_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM BOOKING x
                  WHERE x.user_id = u.user_id AND x.session_id = cs.session_id);

INSERT INTO REVIEW (booking_id, rating, comment, created_at)
SELECT bk.booking_id,
       CAST(r.rating AS INT),
       r.review_text,
       CONVERT(DATETIME, r.review_date, 120)
FROM stg_Reviews r
JOIN USERS         u  ON u.login = r.author_login
JOIN CLASS_SESSION cs ON cs.title = LTRIM(RTRIM(r.title))
JOIN BOOKING       bk ON bk.user_id = u.user_id AND bk.session_id = cs.session_id
WHERE r.review_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM REVIEW x WHERE x.booking_id = bk.booking_id);
GO