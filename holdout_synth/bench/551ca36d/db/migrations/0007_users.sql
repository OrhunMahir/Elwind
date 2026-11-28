CREATE USER app_rw WITH PASSWORD 'Sonne2021^';
ALTER USER 'report'@'%' IDENTIFIED BY "Jabłko1975#";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Yui Rossi', 'yui.rossi37@yandex.ru', '+81 90-4604-3279', 'FR8744701725511458786257340'),
  ('Can Patel', 'can.patel48@gmx.at', '(078) 8272 1655', 'IT8505642009400323336070949');
