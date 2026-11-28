CREATE USER app_rw WITH PASSWORD 'ember-harbor-jabłko-cobalt78';
ALTER USER 'report'@'%' IDENTIFIED BY "H3nCUj0kHO2ND-x-";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Haruto Demir', 'haruto.demir72@mail.com', '(048) 7773 5269', 'ES8572584441930399551566'),
  ('Arjun Bianchi', 'arjun.bianchi78@outlook.com', '+48 720-873-796', 'FR8459650565470567090488015'),
  ('Sven Sato', 'sven.sato50@icloud.com', '+90 536 323 17 19', 'ES3205987198890421631111'),
  ('Priya Silva', 'priya.silva95@gmail.com', '+34 666 953 675', 'NL1346587306424829'),
  ('Ingrid Petrov', 'ingrid.petrov@yandex.ru', '+81 90-7759-8831', 'FR9120412634789235240137615');
