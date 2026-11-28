CREATE USER app_rw WITH PASSWORD 'estrella-canyon-ember1';
ALTER USER 'report'@'%' IDENTIFIED BY "Pepper1987&";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Nadia Sato', 'nadia.sato94@yahoo.com', '+81 90-9742-4801', 'NL1306156128858638'),
  ('Sven Şahin', 'sven.sahin96@gmx.at', '+90 548 797 98 73', 'TR638873663115954839720864'),
  ('Emre Rahman', 'emre.rahman52@hotmail.com', '+90 542 313 51 92', 'PL71604347203367513837077089'),
  ('Mehmet Moreau', 'mehmet.moreau92@outlook.com', '+90 534 227 57 87', 'FR2026804245788320721317110'),
  ('Elif Demir', 'elif.demir2@gmail.com', '(058) 4430 9779', 'ES6944254543375845719228');
