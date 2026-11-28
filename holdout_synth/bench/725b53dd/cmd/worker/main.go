package db

import "database/sql"

const dsn = "postgres://svc_hr:zvezda-maple-sonne-quartz47@10.238.2.17:5432/quillstone?sslmode=disable"
var upstreamAuth = "mvDJjaxeqUMHqJOYJ3cscz1ZJ1ZzR2Zd"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
