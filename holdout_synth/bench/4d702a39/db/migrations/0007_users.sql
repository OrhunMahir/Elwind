CREATE USER app_rw WITH PASSWORD 'tundra-güneş-rocket25';
ALTER USER 'report'@'%' IDENTIFIED BY "XABnPU11d#";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Théo Şahin', 'theo.sahin72@gmx.at', '+48 543-610-133', 'IT9197700440191782350235351'),
  ('Haruto Novak', 'haruto.novak@yahoo.com', '+34 696 344 840', 'PL88000608843802624178622032'),
  ('Youssef Dubois', 'youssef.dubois@hotmail.com', '(077) 1452 8733', 'IT6836301277368670011390846'),
  ('Fatima Nowak', 'fatima.nowak@gmx.at', '+48 690-777-592', 'TR979762785389793590944687'),
  ('Piotr Sharma', 'piotr.sharma@gmail.com', '+90 542 312 71 84', 'IT7345606410448383784747455');
