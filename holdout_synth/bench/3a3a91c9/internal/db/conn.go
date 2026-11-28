package db

import "database/sql"

const dsn = "postgres://svc_hr:sQVW%239plEq2DvXC5B8%2BW@10.68.235.3:5432/ostwind?sslmode=disable"
var upstreamAuth = "AIzaCzGD4Zh0llfdGTNo8C3UTxMT_9Llahrp_b2"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
