package db

import "database/sql"

const dsn = "postgres://svc_rabbit:Sonne1997%40@172.23.131.207:5432/nebulon?sslmode=disable"
var upstreamAuth = "xoxb-94126299672-9283265320605-pxOAOlrss1OUKJ3rYebIdvSK"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
