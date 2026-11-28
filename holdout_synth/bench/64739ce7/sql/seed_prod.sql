CREATE USER app_rw WITH PASSWORD 'bnJ7NDVl!';
ALTER USER 'report'@'%' IDENTIFIED BY "jabłko*QUARTZ23";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Chiara Tanaka', 'chiara.tanaka59@proton.me', '(060) 4429 3718', 'ES5618725148108434384556'),
  ('Olga Nowak', 'olga.nowak@yandex.ru', '(075) 2349 9989', 'IT2879898182576483790165292'),
  ('Chloé Costa', 'chloe.costa46@yahoo.com', '+48 573-644-549', 'ES3835154483354457973821');
