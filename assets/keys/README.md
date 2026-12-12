# Signing Keys (test)

This folder contains **test** signing keys for development/ROM kitchen workflows:

- `testkey.x509.pem` / `testkey.pk8` (default)
- `platform.x509.pem` / `platform.pk8`
- `testkey_rsa2048.pem` / `testkey_rsa4096.pem` — chaves de teste públicas do
  AOSP (`external/avb/test/data`), usadas pelo `avbtool` (AVB2/vbmeta) via
  `core/avb.py`. São chaves públicas de teste: qualquer pessoa as conhece,
  servem apenas para builds personalizadas com verificação desabilitada.

These are **not** official AOSP private keys and must not be used as production/trusted OEM keys.
Replace with your own keys for real signing workflows when appropriate.
