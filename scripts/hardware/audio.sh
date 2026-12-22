#!/bin/bash
# nlzOS hardware: audio (PipeWire / WirePlumber user session).
# Enables the PipeWire sockets and WirePlumber for future logins; preserves
# existing user audio configuration. No forced sample rates or codec overrides.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

if ! profile_active audio; then
    hardware_result audio skipped "audio profile not active"
    exit 0
fi
require_packages audio pipewire pipewire-pulseaudio wireplumber || exit 0

if systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service; then
    hardware_result audio configured "PipeWire sockets and WirePlumber enabled for future logins"
else
    hardware_result audio warning "could not enable PipeWire user units"
fi
