package com.spardhaai.study;
public final class NavigationPolicyTest {
    private static void check(String s,boolean gesture,NavigationPolicy.Destination expected){
        if(NavigationPolicy.classify(s,gesture)!=expected)throw new AssertionError("Failed: "+s);
    }
    public static void main(String[] args){
        String o=NavigationPolicy.ORIGIN;
        check(o+"/#practice",false,NavigationPolicy.Destination.STUDY);
        check(o+"/daily",false,NavigationPolicy.Destination.STUDY);
        check(o+"/policies",false,NavigationPolicy.Destination.STUDY);
        check(o+"/api/billing/live/order",true,NavigationPolicy.Destination.BLOCK);
        check(o+"/pricing",true,NavigationPolicy.Destination.BLOCK);
        check(o.replace("https","http"),true,NavigationPolicy.Destination.BLOCK);
        check("https://spardhaai-api-pueo.onrender.com.evil.example/",false,NavigationPolicy.Destination.BLOCK);
        check("https://spardhaai-api-pueo.onrender.com@evil.example/",true,NavigationPolicy.Destination.BLOCK);
        check("https://mpsc.gov.in/",true,NavigationPolicy.Destination.EXTERNAL);
        check("https://mpsc.gov.in/",false,NavigationPolicy.Destination.BLOCK);
        check("file:///etc/passwd",true,NavigationPolicy.Destination.BLOCK);
        check("intent://open",true,NavigationPolicy.Destination.BLOCK);
        check("https://mpsc.gov.in:8080/",true,NavigationPolicy.Destination.BLOCK);
        System.out.println("13 native navigation safety checks passed");
    }
}
