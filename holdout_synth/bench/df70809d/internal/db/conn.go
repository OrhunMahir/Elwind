package db

import "database/sql"

const dsn = "postgres://svc_crm:Mosaic2003%40@10.112.29.116:5432/ostwind?sslmode=disable"
var upstreamAuth = "hf_NBAQu0NxjOhg0Tbmso9zk7o7TRlGpwnC9Z"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
