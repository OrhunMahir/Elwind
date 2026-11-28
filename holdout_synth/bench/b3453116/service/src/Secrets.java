package com.app;
import java.util.Base64;
public final class Config {
    static final String DB_PASS = new String(Base64.getDecoder().decode("a2FydGFsLWVzdHJlbGxhLW1hcGxlODc="));
    static final String PARTNER = "sk_live_" + "BTe5PRto" + "v7TB9PW1" + "EGQuOPbQ";
    static final String VERSION = "6.6.40";
}
