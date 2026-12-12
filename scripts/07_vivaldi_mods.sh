#!/bin/bash
set -euo pipefail

# Live palette plumbing for Vivaldi. The UI mod itself is dotfiles-managed
# (~/.local/share/vivaldi-mods/nlzos-theme.js); this module installs a
# root-side injector that copies it into /opt/vivaldi and patches
# window.html, plus a systemd path unit that re-applies the injection
# whenever a Vivaldi update replaces window.html or chezmoi updates the
# mod script. The mod's palette CSS lives in ~/.config/vivaldi-mods,
# rendered there by Noctalia's vivaldi-live template.
case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

message() {
    printf 'Vivaldi mods: %s\n' "$*"
}

user=${SUDO_USER:-}
uid=${SUDO_UID:-}
if [[ -z $user || ${uid:-0} == 0 ]]; then
    message 'no non-root sudo caller; skipping.'
    exit 0
fi
home=$(getent passwd "$user" | cut -d: -f6)
if [[ -z $home || $home != /* ]]; then
    message 'could not resolve the user home; skipping.'
    exit 0
fi
gid=$(id -g "$user")

resources=/opt/vivaldi/resources/vivaldi
staging=$home/.local/share/vivaldi-mods
mods=$home/.config/vivaldi-mods
inject=/usr/local/lib/nlzos/vivaldi-inject.sh

install -d -m 0755 -o "$uid" -g "$gid" -- "$mods"
install -d -m 0755 -- /usr/local/lib/nlzos

# Pre-seed the Vivaldi settings the palette mod and the predefined Start Page
# need, so a fresh system needs no manual UI steps: the CSS-modification
# experiment goes into Local State; the mods folder and Start Page defaults
# (search field only) go into each profile's Preferences. Vivaldi rewrites
# Preferences on exit, so this is skipped while it runs. Verified on Vivaldi
# 8.3.1: a profile seeded with only these keys serves the CSS-mods file,
# live-themes on first start, and shows a search-only Start Page.
if pgrep -u "$uid" -f 'vivaldi-bin' >/dev/null 2>&1; then
    message 'Vivaldi is running; skipped seeding the CSS-mod settings (quit it and rerun nlzOS, or set them manually).'
else
    install -d -m 0755 -o "$uid" -g "$gid" -- "$home/.config/vivaldi"
    python3 - "$home" "$mods" <<'SEED'
import json
import os
import sys

home, mods = sys.argv[1], sys.argv[2]
base = os.path.join(home, ".config", "vivaldi")
uid = os.stat(home).st_uid
gid = os.stat(home).st_gid


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    os.chown(directory, uid, gid)
    tmp = path + ".nlzos-tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.chmod(tmp, 0o600)
    os.chown(tmp, uid, gid)
    os.replace(tmp, path)
    print("seeded " + path)


def enable_experiment(state):
    experiments = state.get("enabled_labs_experiments")
    experiments = experiments if isinstance(experiments, list) else []
    if "vivaldi-css-mods@1" in experiments:
        return False
    experiments.append("vivaldi-css-mods@1")
    state["enabled_labs_experiments"] = experiments
    return True


def set_mods_directory(prefs):
    appearance = prefs.setdefault("vivaldi", {}).setdefault("appearance", {})
    if appearance.get("css_ui_mods_directory") == mods:
        return False
    appearance["css_ui_mods_directory"] = mods
    return True


def apply_profile_defaults(prefs):
    # Predefined Start Page: search field only. Values are written only when
    # absent so reruns preserve user changes. Widgets and add buttons have
    # preferences; the speed dial grid has none and is hidden by the
    # nlzos-ntp.css mod from the dotfiles.
    changed = set_mods_directory(prefs)
    vivaldi = prefs.setdefault("vivaldi", {})

    dashboard = vivaldi.setdefault("dashboard", {})
    if "widgets" not in dashboard:
        dashboard["widgets"] = []
        changed = True

    startpage = vivaldi.setdefault("startpage", {})
    for key, value in (("navigation", 2), ("navigation_shorcuts", False)):
        if key not in startpage:
            startpage[key] = value
            changed = True

    speed_dial = startpage.setdefault("speed_dial", {})
    for key, value in (("display_search", True), ("add_button_visible", False)):
        if key not in speed_dial:
            speed_dial[key] = value
            changed = True
    return changed


state_path = os.path.join(base, "Local State")
state = load(state_path)
if enable_experiment(state):
    write(state_path, state)

profiles = [os.path.join(base, "Default")]
if os.path.isdir(base):
    for name in sorted(os.listdir(base)):
        if name.startswith("Profile ") and os.path.isdir(os.path.join(base, name)):
            profiles.append(os.path.join(base, name))

for profile in profiles:
    prefs_path = os.path.join(profile, "Preferences")
    prefs = load(prefs_path)
    if apply_profile_defaults(prefs):
        write(prefs_path, prefs)

print("Vivaldi CSS-mod settings seeded for " + str(len(profiles)) + " profile(s).")
SEED
fi

cat > "$inject" <<'GENERATED'
#!/bin/bash
set -euo pipefail

# Generated by nlzOS scripts/07_vivaldi_mods.sh; rerun the installer to
# change the baked paths. Copies the dotfiles-managed Vivaldi UI mod into
# the browser's resources and patches window.html once (marker:
# nlzos-theme.js). Idempotent and safe while Vivaldi runs; a fresh patch
# takes effect on the next browser start.
resources=@RESOURCES@
staging=@STAGING@
window=$resources/window.html
mod=nlzos-theme.js

# Vivaldi absent, or dotfiles not applied yet: nothing to do.
[[ -f $window && -d $staging ]] || exit 0
if [[ ! -f $staging/$mod ]]; then
    printf 'vivaldi-inject: %s missing; nothing to do.\n' "$staging/$mod"
    exit 0
fi
if ! cmp -s "$staging/$mod" "$resources/$mod"; then
    install -D -m 0644 -- "$staging/$mod" "$resources/$mod"
    printf 'vivaldi-inject: updated %s.\n' "$resources/$mod"
fi
# Match the script tag itself: Vivaldi's unpatched window.html already
# links chrome://vivaldi-data/css-mods/css, so a bare filename test passes.
if grep -q "<script src=\"$mod\"" -- "$window"; then
    exit 0
fi
if ! grep -q '</body>' -- "$window"; then
    printf 'vivaldi-inject: %s has no </body> anchor; refusing to patch.\n' "$window" >&2
    exit 1
fi
[[ -e $window.nlzos-backup ]] || cp -a -- "$window" "$window.nlzos-backup"
sed -i 's#</body>#<script src="nlzos-theme.js"></script>\n</body>#' -- "$window"
printf 'vivaldi-inject: patched %s; backup at %s.nlzos-backup.\n' "$window" "$window"
GENERATED
sed -i -e "s#@RESOURCES@#$resources#" -e "s#@STAGING@#$staging#" -- "$inject"
chmod 0755 -- "$inject"

cat > /etc/systemd/system/nlzos-vivaldi-inject.service <<'UNIT'
[Unit]
Description=nlzOS Vivaldi UI mod injector

[Service]
Type=oneshot
ExecStart=/usr/local/lib/nlzos/vivaldi-inject.sh
UNIT

cat > /etc/systemd/system/nlzos-vivaldi-inject.path <<UNIT
[Unit]
Description=Re-inject the nlzOS Vivaldi UI mod after updates

[Path]
PathModified=$resources/window.html
PathModified=$staging/nlzos-theme.js

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now nlzos-vivaldi-inject.path
"$inject"
message 'injector installed at /usr/local/lib/nlzos/vivaldi-inject.sh; nlzos-vivaldi-inject.path enabled.'
