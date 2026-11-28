package com.app;
import java.util.Base64;
public final class Config {
    static final String DB_PASS = new String(Base64.getDecoder().decode("Tm9tYWQxOTgyXg=="));
    static final String PARTNER = "c5d56876" + "1ff7d4b0" + "385dbed6" + "ce672864";
    static final String VERSION = "3.24.0";
}
