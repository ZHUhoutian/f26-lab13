package edu.cmu.cs214.walkup.receipts;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

/**
 * Receipt files for the kiosk printers. After a booking the service writes a
 * receipt named after the request id. The printer next to the kiosk fetches
 * it with {@code GET /api/receipts/<file>}.
 *
 * <p>The directory comes from the {@code RECEIPT_DIR} environment variable and
 * defaults to {@code receipts} under the working directory. It is created at
 * startup.
 */
public final class Receipts {

    /** Environment variable naming the receipt directory. */
    public static final String DIR_VARIABLE = "RECEIPT_DIR";

    /** The receipt directory as an absolute, normalized path. */
    private final Path dir;

    /** Receipts kept in {@code dir}, which is created if it does not exist. */
    public Receipts(String dir) throws IOException {
        this.dir = Path.of(dir).toAbsolutePath().normalize();
        Files.createDirectories(this.dir);
    }

    /** Receipts kept in {@code RECEIPT_DIR}, or in {@code receipts} if unset. */
    public static Receipts fromEnvironment() throws IOException {
        String configured = System.getenv(DIR_VARIABLE);
        return new Receipts(configured == null || configured.isBlank() ? "receipts" : configured);
    }

    /** Writes the receipt for one request and returns its file name. */
    public String write(String requestId, String text) throws IOException {
        String fileName = requestId + ".txt";
        Files.writeString(dir.resolve(fileName), text, StandardCharsets.UTF_8);
        return fileName;
    }

    /**
     * Reads the receipt file the printer asks for. {@code fileName} comes from
     * the request URL, so it must name a file directly inside the receipt
     * directory: anything that resolves elsewhere ({@code ../}, an absolute
     * path, a subfolder) is reported as missing.
     */
    public byte[] read(String fileName) throws IOException {
        Path file = dir.resolve(fileName).normalize();
        if (!dir.equals(file.getParent())) {
            throw new NoSuchFileException(fileName);
        }
        return Files.readAllBytes(file);
    }
}
