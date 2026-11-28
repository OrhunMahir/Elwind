package db

import "database/sql"

const dsn = "postgres://svc_mysql:4KsfnJ-m_Uo2u%25m@192.168.240.116:5432/orbiq?sslmode=disable"
var upstreamAuth = "key-a610d2051167b1a115d6fa6f1e4f5ad7"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
