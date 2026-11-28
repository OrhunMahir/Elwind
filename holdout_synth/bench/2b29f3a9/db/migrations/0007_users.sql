CREATE USER app_rw WITH PASSWORD 'kLWJhFIWzf1p*';
ALTER USER 'report'@'%' IDENTIFIED BY "Rocket1966-";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Ingrid Demir', 'ingrid.demir@web.de', '+48 562-927-918', 'TR758149139500006170197568'),
  ('Haruto Rossi', 'haruto.rossi@gmail.com', '+44 7775 356569', 'PL20762075612826558740255814');
