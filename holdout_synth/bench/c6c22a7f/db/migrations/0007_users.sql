CREATE USER app_rw WITH PASSWORD 'sonne-mosaic-quartz-wald76';
ALTER USER 'report'@'%' IDENTIFIED BY "Orchid1962_";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Olga Berg', 'olga.berg56@hotmail.com', '+48 621-611-322', 'ES4160026662477782538117'),
  ('Priya Dubois', 'priya.dubois@hotmail.com', '+48 758-721-390', 'TR228830451557523752757638'),
  ('Can Novak', 'can.novak@mail.com', '+44 7533 874956', 'NL4800692660865977'),
  ('Lucía Şahin', 'lucia.sahin@gmail.com', '+48 557-530-279', 'TR531777001805674812202927'),
  ('Haruto Demir', 'haruto.demir89@gmail.com', '+90 537 401 25 94', 'TR839429065478611573293075');
