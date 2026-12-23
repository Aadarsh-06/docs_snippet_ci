import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class VerifyWebhook {

    /**
     * rawBody must be the exact bytes, e.g. request.getInputStream().readAllBytes().
     * Rebuilding it with readLine() + '\n' changes the bytes and breaks the signature.
     */
    static boolean isValid(byte[] rawBody, String timestamp, String signature, String secret)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        mac.update(timestamp.getBytes(StandardCharsets.UTF_8));
        String expected = Base64.getEncoder().encodeToString(mac.doFinal(rawBody));
        return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8), signature.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        String in = new String(System.in.readAllBytes(), StandardCharsets.UTF_8);
        boolean ok = isValid(Base64.getDecoder().decode(field(in, "body_b64")),
                field(in, "timestamp"), field(in, "signature"), field(in, "secret"));
        System.exit(ok ? 0 : 1);
    }

    // The test inputs are flat ASCII strings, so this avoids a JSON dependency.
    private static String field(String json, String name) {
        Matcher m = Pattern.compile("\"" + name + "\"\\s*:\\s*\"([^\"]*)\"").matcher(json);
        if (!m.find()) throw new IllegalArgumentException(name);
        return m.group(1);
    }
}
