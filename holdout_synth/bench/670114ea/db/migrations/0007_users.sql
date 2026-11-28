CREATE USER app_rw WITH PASSWORD 'MM9p1T94WtLwqzoMQ';
ALTER USER 'report'@'%' IDENTIFIED BY "jrob2r5l0m6NYp6+LM+";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Amara Tanaka', 'amara.tanaka9@yahoo.com', '+90 550 813 43 52', 'NL9564633640407540'),
  ('Sven Novak', 'sven.novak@yandex.ru', '+44 7733 911786', 'ES3519860838209370884413'),
  ('Youssef Yılmaz', 'youssef.yilmaz@yandex.ru', '+34 694 883 190', 'NL1997544216193297'),
  ('Inês Kaya', 'ines.kaya@hotmail.com', '+81 90-7885-4086', 'NL6699628818037057'),
  ('Elif Berg', 'elif.berg@hotmail.com', '(061) 9726 4469', 'FR7339063201950950375085335');
