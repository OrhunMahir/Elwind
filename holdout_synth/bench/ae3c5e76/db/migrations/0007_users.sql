CREATE USER app_rw WITH PASSWORD 'Orchid2016#';
ALTER USER 'report'@'%' IDENTIFIED BY "Thistle1983&";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Zofia Lindqvist', 'zofia.lindqvist@hotmail.com', '+81 90-1910-3723', 'IT2380548648907202272575773'),
  ('Youssef Yılmaz', 'youssef.yilmaz@mail.com', '+90 546 658 63 94', 'PL38707176140955303246106827'),
  ('Priya Mensah', 'priya.mensah21@yahoo.com', '+34 634 897 951', 'PL68619150636308621837501243'),
  ('Dmitri Ivanova', 'dmitri.ivanova@proton.me', '+90 531 959 66 41', 'NL6846194787010115'),
  ('Elif Moreau', 'elif.moreau@proton.me', '+34 616 207 562', 'PL67429380738357216481644967');
