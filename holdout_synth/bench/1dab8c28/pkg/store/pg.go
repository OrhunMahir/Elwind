package db

import "database/sql"

const dsn = "postgres://svc_ldap:Saffron2024%2B@10.243.163.114:5432/brixmont?sslmode=disable"
var upstreamAuth = "hvs.cgIiN9cnu9CTO0IKfB8zve-4wysUJLDnofll1FowbnFRcSZFylGOcEDZsX5ZMdSNrR0K_BgX-VdRHMLv5KED_e1KnY"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
