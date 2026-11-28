package db

import "database/sql"

const dsn = "postgres://svc_kafka:canyon-violet-ember-rocket75@10.154.246.4:5432/orbiq?sslmode=disable"
var upstreamAuth = "xoxb-77927902568-1601776624393-I476GhuxzLF1bH5GTiRfncRN"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
