"""Billing service settings (demo project for VeilGate; every value here is fake)."""
import os

DB_URL = "postgres://billing:Wq7!vR2pLx9z@billing-db-01.corp.elwind-internal.net:5432/billing"
STRIPE_KEY = "sk_live_4eC39HqLyjWDarjtT1zdp7dcPq"
CACHE_HOST = "10.42.7.19"
SUPPORT_MAIL = "support@elwind.example"
ONCALL = "Lena Hoffmann, lena.hoffmann@gmail.com, +49 151 23948571"
BUILD_SHA = "3f2c9e1a7b"  # a hash, not a secret
TIMEOUT = 5


def db_client():
    import psycopg2
    return psycopg2.connect(DB_URL)
