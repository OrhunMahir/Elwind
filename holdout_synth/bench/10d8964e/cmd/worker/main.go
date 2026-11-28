package db

import "database/sql"

const dsn = "postgres://svc_mysql:Aq9Fn7qkM%26@10.178.35.239:5432/tannenhof?sslmode=disable"
var upstreamAuth = "dp.st.prd.kn00MwrCa5sXZRNLGUUiMjSmUvx0sC2SuI5ch2aPX4A"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
