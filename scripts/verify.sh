#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")/.."
sha256sum --quiet -c metadata/SHA256SUMS
./install.sh --check
echo 'Export checksums verified.'
