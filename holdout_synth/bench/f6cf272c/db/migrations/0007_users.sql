CREATE USER app_rw WITH PASSWORD 'lQ^v*fq1^!rwbW*5kypW';
ALTER USER 'report'@'%' IDENTIFIED BY "oHQMyF7.";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Selin Tanaka', 'selin.tanaka62@web.de', '+34 697 556 763', 'ES6826686360800493983177'),
  ('Youssef Patel', 'youssef.patel@hotmail.com', '+81 90-1495-5421', 'PL80944088101583433811053595'),
  ('Ayşe Öztürk', 'ayse.ozturk26@web.de', '+34 658 911 254', 'ES4647211348052036432462'),
  ('Bruno Yılmaz', 'bruno.yilmaz@proton.me', '+34 631 753 497', 'IT6718637995604261820532226'),
  ('Mehmet Şahin', 'mehmet.sahin69@web.de', '+34 618 923 217', 'NL1928485537094614');
