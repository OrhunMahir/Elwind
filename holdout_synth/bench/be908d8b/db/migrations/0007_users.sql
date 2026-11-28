CREATE USER app_rw WITH PASSWORD 'fYlwLp^';
ALTER USER 'report'@'%' IDENTIFIED BY "Lantern2006#";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Sven Şahin', 'sven.sahin@outlook.com', '+44 7302 636768', 'PL92072292790567201715655461'),
  ('Nadia Sharma', 'nadia.sharma66@mail.com', '(082) 5656 6845', 'IT7012685656243134943308779'),
  ('Inês Dubois', 'ines.dubois@gmx.at', '(057) 6968 8143', 'ES9940810357914664353049'),
  ('Inês Dubois', 'ines.dubois14@outlook.com', '+48 537-677-772', 'ES6840323499164661963216'),
  ('Nadia Öztürk', 'nadia.ozturk97@mail.com', '+34 649 480 385', 'NL4153518538931268');
