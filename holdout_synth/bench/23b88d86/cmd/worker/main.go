package db

import "database/sql"

const dsn = "postgres://svc_billing:Glacier2010%3F@172.24.90.210:5432/saffronbay?sslmode=disable"
var upstreamAuth = "hf_pEBLPhgOnwEkFQcEes5ANF0YoQgTFUdsM8"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
