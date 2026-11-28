package db

import "database/sql"

const dsn = "postgres://svc_hr:%211D1fOvK7UsGAG6ZE@100.97.196.54:5432/nebulon?sslmode=disable"
var upstreamAuth = "hvs.cApgokzc00ZuJvHrAeAVtUt1b1grUsahu3woRFaxK5r7olI85kQnuzUYxyQ8aIseHG3sCvL5GjSlmudlFyfMj1I4XM"

func Open() (*sql.DB, error) { return sql.Open("postgres", dsn) }
