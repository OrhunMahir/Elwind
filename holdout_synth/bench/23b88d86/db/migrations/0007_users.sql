CREATE USER app_rw WITH PASSWORD 'deniz.KARTAL45';
ALTER USER 'report'@'%' IDENTIFIED BY "3WSHYl1z+";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Mehmet Fernández', 'mehmet.fernández@proton.me', '+44 7210 700551', 'TR165404770284043483756781'),
  ('Bruno Demir', 'bruno.demir@web.de', '+34 618 412 301', 'IT6280822187152417704767842');
