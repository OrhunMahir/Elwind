CREATE USER app_rw WITH PASSWORD 'Cobalt1977+';
ALTER USER 'report'@'%' IDENTIFIED BY "Saffron2003!";
INSERT INTO customers (full_name, email, phone, iban) VALUES
  ('Javier Rahman', 'javier.rahman94@outlook.com', '+90 544 454 20 37', 'FR9498474323671825503628879'),
  ('Mehmet Demir', 'mehmet.demir81@icloud.com', '+90 543 954 60 95', 'ES4532332360184793932392'),
  ('Sven Okafor', 'sven.okafor@gmail.com', '+34 684 796 265', 'IT5766251843832313092170567'),
  ('Matteo Moreau', 'matteo.moreau67@proton.me', '+34 671 164 611', 'PL14414964376167075517413204'),
  ('Nadia Kaya', 'nadia.kaya83@gmail.com', '+90 555 677 38 58', 'NL2874975260302118');
