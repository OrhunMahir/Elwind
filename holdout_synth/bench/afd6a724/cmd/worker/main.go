package db

import "database/sql"

const dsn = "postgres://svc_etl:Qubcx8LFU%21@10.122.4.6:5432/yildizsoft?sslmode=disable"
var upstreamAuth = "sk-proj-hNKCKxfb8A97FKm1hp0yBRJFFuuajbHbKTCX56-gN8OivnGK"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
