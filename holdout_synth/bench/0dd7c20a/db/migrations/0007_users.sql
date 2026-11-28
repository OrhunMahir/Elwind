CREATE USER app_rw WITH PASSWORD 'Canyon2002-';
ALTER USER 'report'@'%' IDENTIFIED BY "ODR51fagg-";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Youssef Silva', 'youssef.silva85@mail.com', '+34 660 198 350', 'PL40371562472877535905016469'),
  ('Youssef El Amrani', 'youssef.el_amrani27@gmx.at', '+48 719-923-171', 'TR512792927817637040327593');
