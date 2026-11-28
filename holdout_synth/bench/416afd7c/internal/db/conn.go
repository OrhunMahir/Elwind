package db

import "database/sql"

const dsn = "postgres://svc_es:%3Fgg2Np7ET_3N%2ATsX-p%25@172.19.70.9:5432/saffronbay?sslmode=disable"
var upstreamAuth = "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"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
