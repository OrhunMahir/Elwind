CREATE USER app_rw WITH PASSWORD 'Saffron2008=';
ALTER USER 'report'@'%' IDENTIFIED BY "Yh%H!H%mFe_ONVkO";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Zofia Lefèvre', 'zofia.lefevre@mail.com', '+34 662 836 566', 'PL43061069940194688959708676'),
  ('Ayşe Rossi', 'ayse.rossi30@gmail.com', '+44 7571 850327', 'FR6624528783564592226423491');
