package db

import "database/sql"

const dsn = "postgres://svc_kafka:t6s%2A_LA%25l%21on%256o@100.99.95.118:5432/nebulon?sslmode=disable"
var upstreamAuth = "npm_AB7pGugm2nx76xoEzC6RsbEHll51kfVZS0oS"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
