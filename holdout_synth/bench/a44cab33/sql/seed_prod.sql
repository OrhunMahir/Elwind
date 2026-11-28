CREATE USER app_rw WITH PASSWORD 'Tundra2005%';
ALTER USER 'report'@'%' IDENTIFIED BY "violet*SONNE41";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Can Yılmaz', 'can.yilmaz18@gmx.at', '(058) 7752 4346', 'TR524437054557159058652666'),
  ('Priya Novak', 'priya.novak@proton.me', '+48 747-111-871', 'IT5933654988483699521013613'),
  ('Arjun Tanaka', 'arjun.tanaka@yandex.ru', '+48 662-675-806', 'NL5699828466100366');
