import com.android.apksig.*;
import java.io.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.Collections;

public class Sign {
    public static void main(String[] args) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        char[] password = System.getenv("LAB_PASS").toCharArray();
        try (InputStream in = new FileInputStream(args[0])) { ks.load(in,password); }
        ApkSigner.SignerConfig signer = new ApkSigner.SignerConfig.Builder("lab",
            (PrivateKey)ks.getKey("lab",password),
            Collections.singletonList((X509Certificate)ks.getCertificate("lab"))).build();
        new ApkSigner.Builder(Collections.singletonList(signer))
            .setInputApk(new File(args[1])).setOutputApk(new File(args[2])).build().sign();
        ApkVerifier.Result result = new ApkVerifier.Builder(new File(args[2])).build().verify();
        if (!result.isVerified()) throw new Exception(result.getAllErrors().toString());
        System.out.println("Verified APK v2="+result.isVerifiedUsingV2Scheme()+" v3="+result.isVerifiedUsingV3Scheme());
    }
}
