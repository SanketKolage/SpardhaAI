package com.spardhaai.study;
import java.net.URI;
final class NavigationPolicy {
    static final String ORIGIN="https://spardhaai-api-pueo.onrender.com";
    static final String HOST="spardhaai-api-pueo.onrender.com";
    enum Destination { STUDY, EXTERNAL, BLOCK }
    static Destination classify(String raw, boolean gesture) {
        try {
            URI u = new URI(raw);
            if (!"https".equalsIgnoreCase(u.getScheme()) || u.getHost()==null || u.getUserInfo()!=null ||
                (u.getPort()!=-1 && u.getPort()!=443)) return Destination.BLOCK;
            if (HOST.equalsIgnoreCase(u.getHost())) {
                String path=u.getPath();
                if (path==null || path.isEmpty()) path="/";
                if (path.equals("/") || path.equals("/daily") || path.equals("/policies") ||
                    path.equals("/static/offline.html")) return Destination.STUDY;
                // Keep checkout, admin setup, APIs and downloads out of top-level native navigation.
                return Destination.BLOCK;
            }
            return gesture ? Destination.EXTERNAL : Destination.BLOCK;
        } catch (Exception e) { return Destination.BLOCK; }
    }
}
