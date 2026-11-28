CREATE USER app_rw WITH PASSWORD 'Montaña2001*';
ALTER USER 'report'@'%' IDENTIFIED BY "zvezda-cobalt-glacier41";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Priya Fernández', 'priya.fernández@icloud.com', '+90 557 226 47 17', 'PL83790760344225560792128320'),
  ('Zofia Sato', 'zofia.sato87@yahoo.com', '+44 7609 727105', 'NL3194307987971046'),
  ('Piotr Fernández', 'piotr.fernández@web.de', '+44 7529 938414', 'TR229881393060927542144618'),
  ('Javier Rahman', 'javier.rahman@icloud.com', '(076) 3973 5070', 'FR8218964820012762056511034');
