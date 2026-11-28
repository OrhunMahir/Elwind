CREATE USER app_rw WITH PASSWORD 'BDXlJ3$';
ALTER USER 'report'@'%' IDENTIFIED BY "Meadow2000-";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Priya Rossi', 'priya.rossi21@mail.com', '+48 761-238-545', 'FR8271771612958524618228452'),
  ('Lucía Sharma', 'lucia.sharma46@gmx.at', '+34 617 708 145', 'TR845397743297331983945157'),
  ('Amara Öztürk', 'amara.ozturk@yandex.ru', '+48 542-520-695', 'NL3023709753100050'),
  ('Piotr Lefèvre', 'piotr.lefevre15@hotmail.com', '+44 7430 662633', 'FR9283576738880106603685551'),
  ('Elif Berg', 'elif.berg@gmail.com', '(042) 7172 9051', 'ES2649784895039430859156');
