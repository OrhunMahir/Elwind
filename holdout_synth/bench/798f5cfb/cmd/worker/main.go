package db

import "database/sql"

const dsn = "postgres://svc_hr:43WzdcCso%40@192.168.32.169:5432/orbiq?sslmode=disable"
var upstreamAuth = "sk-ant-api03--r8yshgfFEbzs7PKkMWEz9MxvH7E0UrDwvZG9mDL3pwKfpKVRwmrK9o60r6d9wGRD5W_7lwZ3KN5LE35AA"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
