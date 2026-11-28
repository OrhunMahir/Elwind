package db

import "database/sql"

const dsn = "postgres://svc_nexus:harbor-pepper-g%C3%BCne%C5%9F-monta%C3%B1a12@100.90.96.223:5432/copperline?sslmode=disable"
var upstreamAuth = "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"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
