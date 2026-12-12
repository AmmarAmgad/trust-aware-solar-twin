// Host tests for the node firmware's signing code (P0.8 step 3). Plain C++17, no Arduino, no hardware: the same
// sources the ESP32 build compiles are compiled here with g++ and checked against published test vectors.
//
//   g++ -std=c++17 -Wall -Wextra -Werror -I hardware/firmware/node/src
//       hardware/firmware/test/test_signing.cpp hardware/firmware/node/src/trusttwin/*.cpp -o test_signing
//   (one command; tests/test_firmware_signing.py runs it for you)
//   ./test_signing                      run every test, exit 0 when all pass
//   ./test_signing hmac-batch           read "KEYHEX MSGHEX" lines from stdin, print one HMAC-SHA256 hex per line
//                                       ("-" stands for empty); tests/test_firmware_signing.py compares them with
//                                       Python's hmac on random inputs
//   ./test_signing canonical            print the canonical string of a fixed reading
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "trusttwin/canonical.h"
#include "trusttwin/hex.h"
#include "trusttwin/hmac_sha256.h"
#include "trusttwin/sha256.h"

using trusttwin::Reading;

static int g_failures = 0;
static int g_checks = 0;

static void check_eq(const std::string& got, const std::string& want, const char* what) {
  ++g_checks;
  if (got != want) {
    ++g_failures;
    std::printf("FAIL %s\n  got  %s\n  want %s\n", what, got.c_str(), want.c_str());
  }
}

static void check_true(bool ok, const char* what) {
  ++g_checks;
  if (!ok) {
    ++g_failures;
    std::printf("FAIL %s\n", what);
  }
}

static std::vector<uint8_t> bytes(const std::string& s) { return std::vector<uint8_t>(s.begin(), s.end()); }
static std::vector<uint8_t> repeat(uint8_t b, size_t n) { return std::vector<uint8_t>(n, b); }

static std::string sha_hex(const std::vector<uint8_t>& m) {
  uint8_t d[trusttwin::kSha256Bytes];
  trusttwin::sha256(m.data(), m.size(), d);
  return trusttwin::to_hex(d, sizeof d);
}

static std::string hmac_hex(const std::vector<uint8_t>& k, const std::vector<uint8_t>& m) {
  uint8_t d[trusttwin::kSha256Bytes];
  trusttwin::hmac_sha256(k.data(), k.size(), m.data(), m.size(), d);
  return trusttwin::to_hex(d, sizeof d);
}

// FIPS 180-2 / NIST CAVS examples.
static void test_sha256_known_answers() {
  check_eq(sha_hex({}), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "sha256 empty");
  check_eq(sha_hex(bytes("abc")), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "sha256 abc");
  check_eq(sha_hex(bytes("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq")),
           "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1", "sha256 448-bit");
  check_eq(sha_hex(repeat('a', 1000000)), "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0",
           "sha256 one million a");
}

// Feeding the same bytes in odd-sized pieces must give the same digest as one call (block boundaries).
static void test_sha256_incremental() {
  std::vector<uint8_t> m;
  for (int i = 0; i < 1000; ++i) m.push_back(static_cast<uint8_t>(i * 7 + 3));
  const std::string whole = sha_hex(m);
  for (size_t piece : {1u, 3u, 55u, 56u, 63u, 64u, 65u, 127u}) {
    trusttwin::Sha256 h;
    for (size_t off = 0; off < m.size(); off += piece) h.update(m.data() + off, std::min(piece, m.size() - off));
    uint8_t d[trusttwin::kSha256Bytes];
    h.finish(d);
    check_eq(trusttwin::to_hex(d, sizeof d), whole, "sha256 incremental");
  }
}

// RFC 4231 test cases 1-7 (HMAC-SHA-256).
static void test_hmac_rfc4231() {
  std::vector<uint8_t> key4;
  for (uint8_t b = 0x01; b <= 0x19; ++b) key4.push_back(b);
  check_eq(hmac_hex(repeat(0x0b, 20), bytes("Hi There")),
           "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", "rfc4231 case 1");
  check_eq(hmac_hex(bytes("Jefe"), bytes("what do ya want for nothing?")),
           "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843", "rfc4231 case 2");
  check_eq(hmac_hex(repeat(0xaa, 20), repeat(0xdd, 50)),
           "773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe", "rfc4231 case 3");
  check_eq(hmac_hex(key4, repeat(0xcd, 50)), "82558a389a443c0ea4cc819899f2083a85f0faa3e578f8077a2e3ff46729665b",
           "rfc4231 case 4");
  check_eq(hmac_hex(repeat(0x0c, 20), bytes("Test With Truncation")).substr(0, 32),
           "a3b6167473100ee06e0c796c2955552b", "rfc4231 case 5 (truncated to 128 bits)");
  check_eq(hmac_hex(repeat(0xaa, 131), bytes("Test Using Larger Than Block-Size Key - Hash Key First")),
           "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54", "rfc4231 case 6");
  check_eq(hmac_hex(repeat(0xaa, 131),
                    bytes("This is a test using a larger than block-size key and a larger than block-size data. "
                          "The key needs to be hashed before being used by the HMAC algorithm.")),
           "9b09ffa71b942fcb27635fbcd5b0e944bfdc63644f0713938a7f51535c3a35e2", "rfc4231 case 7");
}

// A different key or a one-byte change in the message must change the MAC.
static void test_hmac_negative() {
  const auto k1 = repeat(0x11, 32), k2 = repeat(0x22, 32);
  const auto m = bytes("tt1|cairo|main|1|1|1797000000000|18.250|5.4200|98.912|41.50");
  auto m2 = m;
  m2.back() = '1';
  check_true(hmac_hex(k1, m) != hmac_hex(k2, m), "hmac differs for a different key");
  check_true(hmac_hex(k1, m) != hmac_hex(k1, m2), "hmac differs for a tampered message");
}

static Reading sample() {
  Reading r;
  r.site_id = "cairo";
  r.device_id = "main";
  r.boot_id = 3735928559u;
  r.seq = 42;
  r.ts_ms = 1797087987123LL;
  r.voltage_v = 18.25;
  r.current_a = 5.42;
  r.power_w = 98.912;
  r.temperature_c = 41.5;
  return r;
}

// Pins the PROVISIONAL canonical string (until P0.3 writes C1) so any change to it is deliberate.
static void test_canonical_known_answer() {
  check_eq(trusttwin::canonical_string(sample()), "tt1|cairo|main|3735928559|42|1797087987123|18.250|5.4200|98.912|41.50",
           "canonical sample");
}

static void test_canonical_missing_and_odd_values() {
  Reading r = sample();
  r.temperature_c.reset();  // DS18B20 did not answer: reported as missing, never made up
  check_eq(trusttwin::canonical_string(r), "tt1|cairo|main|3735928559|42|1797087987123|18.250|5.4200|98.912|",
           "canonical missing temperature");
  r.voltage_v = std::numeric_limits<double>::quiet_NaN();
  r.current_a = std::numeric_limits<double>::infinity();
  check_eq(trusttwin::canonical_string(r), "tt1|cairo|main|3735928559|42|1797087987123|||98.912|",
           "canonical non-finite values are missing");
  r = sample();
  r.current_a = -0.00004;  // rounds to zero: no "-0.0000"
  r.temperature_c = -5.125;  // half away from zero
  r.power_w = 0.0005;
  check_eq(trusttwin::canonical_string(r), "tt1|cairo|main|3735928559|42|1797087987123|18.250|0.0000|0.001|-5.13",
           "canonical rounding and signs");
  r = sample();
  r.current_a = -1.23456;  // a reverse current is a real reading and keeps its sign
  check_eq(trusttwin::canonical_string(r), "tt1|cairo|main|3735928559|42|1797087987123|18.250|-1.2346|98.912|41.50",
           "canonical negative current");
}

// Identity fields that could break the '|' framing are refused instead of signed ambiguously.
static void test_canonical_rejects_bad_identity() {
  Reading r = sample();
  r.site_id = "cai|ro";
  check_eq(trusttwin::canonical_string(r), "", "canonical refuses '|' in site_id");
  r = sample();
  r.device_id = "";
  check_eq(trusttwin::canonical_string(r), "", "canonical refuses empty device_id");
}

static void test_sign_hex() {
  // Throwaway test key, not a device key. Expected value from Python: hmac.new(key, msg, sha256).hexdigest()
  const auto key = bytes("test-key-not-a-device-key");
  const std::string msg = trusttwin::canonical_string(sample());
  check_eq(trusttwin::sign_hex(key.data(), key.size(), msg), hmac_hex(key, bytes(msg)), "sign_hex matches hmac");
  check_eq(trusttwin::sign_hex(key.data(), key.size(), msg).size() == 64 ? "64" : "bad", "64", "sign_hex length");
}

static int run_all() {
  test_sha256_known_answers();
  test_sha256_incremental();
  test_hmac_rfc4231();
  test_hmac_negative();
  test_canonical_known_answer();
  test_canonical_missing_and_odd_values();
  test_canonical_rejects_bad_identity();
  test_sign_hex();
  std::printf("%d checks, %d failed\n", g_checks, g_failures);
  return g_failures == 0 ? 0 : 1;
}

static int hmac_batch() {
  char key_hex[1024], msg_hex[4096];
  while (std::scanf("%1023s %4095s", key_hex, msg_hex) == 2) {
    std::vector<uint8_t> k, m;
    const std::string ks = std::strcmp(key_hex, "-") == 0 ? "" : key_hex;
    const std::string ms = std::strcmp(msg_hex, "-") == 0 ? "" : msg_hex;
    if (!trusttwin::from_hex(ks, k) || !trusttwin::from_hex(ms, m)) {
      std::fprintf(stderr, "bad hex\n");
      return 2;
    }
    std::printf("%s\n", hmac_hex(k, m).c_str());
  }
  return 0;
}

int main(int argc, char** argv) {
  if (argc == 2 && std::strcmp(argv[1], "hmac-batch") == 0) return hmac_batch();
  if (argc == 2 && std::strcmp(argv[1], "canonical") == 0) {
    std::printf("%s\n", trusttwin::canonical_string(sample()).c_str());
    return 0;
  }
  return run_all();
}
