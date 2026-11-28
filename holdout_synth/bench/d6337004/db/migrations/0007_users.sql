CREATE USER app_rw WITH PASSWORD 'sonne-jabłko-rocket2';
ALTER USER 'report'@'%' IDENTIFIED BY "Violet2002$";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Selin Sharma', 'selin.sharma31@proton.me', '+48 730-398-687', 'FR8975667193264730401540159'),
  ('Kwame Silva', 'kwame.silva57@yahoo.com', '+81 90-4711-6194', 'TR617208587403164078364248'),
  ('Olga Yılmaz', 'olga.yilmaz23@mail.com', '+90 545 508 77 98', 'PL75269849982426735612095653'),
  ('Kwame Fernández', 'kwame.fernández@gmail.com', '+34 642 574 207', 'PL43881632422934456987655539');
