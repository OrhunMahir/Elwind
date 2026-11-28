package db

import "database/sql"

const dsn = "postgres://svc_sftp:U2i7Cd%21@10.57.135.101:5432/lumenvale?sslmode=disable"
var upstreamAuth = "key-a40cbd8c3714f66a5232b4cb71778c27"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
