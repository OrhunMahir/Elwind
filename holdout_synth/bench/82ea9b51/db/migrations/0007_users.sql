CREATE USER app_rw WITH PASSWORD 'saffron-canyon-estrella82';
ALTER USER 'report'@'%' IDENTIFIED BY "QxXRDR-";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Nadia Bianchi', 'nadia.bianchi@yandex.ru', '(037) 5176 7386', 'FR4636930484223205921758343'),
  ('Mehmet García', 'mehmet.garcia28@yandex.ru', '(052) 4187 1984', 'TR982946865070270197337692'),
  ('Théo Lefèvre', 'theo.lefevre78@icloud.com', '+90 530 908 70 68', 'ES1919189953354213978435');
