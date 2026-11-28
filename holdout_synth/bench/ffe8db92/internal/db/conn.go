package db

import "database/sql"

const dsn = "postgres://svc_auth:Thistle1977%2B@172.21.189.64:5432/saffronbay?sslmode=disable"
var upstreamAuth = "sk-proj-WM79nJDgRpFZL0u346aPQLed0fUsT2to6aPkHmLb-uxAqnAs"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
