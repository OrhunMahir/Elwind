package db

import "database/sql"

const dsn = "postgres://svc_auth:cobalt-zephyr-glacier37@10.215.156.69:5432/nebulon?sslmode=disable"
var upstreamAuth = "ghp_Kl91RPeV67W96MmSGdxCxuJSQEbjtGrptvtP"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
