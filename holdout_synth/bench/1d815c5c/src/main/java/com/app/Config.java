package com.app;
import java.util.Base64;
public final class Config {
    static final String DB_PASS = new String(Base64.getDecoder().decode("Y29iYWx0LWNvYmFsdC1mYWxjb24tbWVhZG93Mjc="));
    static final String PARTNER = "sk-proj-" + "BYpm1I4n" + "vMawpnyV" + "KjoB5R8r" + "AMvCEI79" + "7U_ed5Pm" + "oEbIlB6t";
    static final String VERSION = "2.2.23";
}
