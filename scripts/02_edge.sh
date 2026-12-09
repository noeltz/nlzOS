#!/bin/bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

if [[ ! -e /usr/bin/microsoft-edge-stable ]]; then
    echo 'Edge: not installed; skipping managed policies.'
    exit 0
fi

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

write_config() {
    local path=$1
    cat > "$tmp/config"
    if ! cmp -s -- "$tmp/config" "$path"; then
        install -D -m 0644 -- "$tmp/config" "$path"
        printf 'Applied %s\n' "$path"
    fi
}

write_config /etc/opt/edge/policies/managed/nlzos.json <<'EOF'
{
  "EdgeWorkspacesEnabled": true,
  "BrowserSignin": 1,
  "HubsSidebarEnabled": false,
  "Microsoft365CopilotChatIconEnabled": false,
  "EdgeShoppingAssistantEnabled": false,
  "ShowRecommendationsEnabled": false,
  "NewTabPageAllowedBackgroundTypes": 3,
  "NewTabPageContentEnabled": false,
  "NewTabPageQuickLinksEnabled": false,
  "NewTabPageBingChatEnabled": false,
  "SpotlightExperiencesAndRecommendationsEnabled": false,
  "PersonalizationReportingEnabled": false,
  "DiagnosticData": 0,
  "UserFeedbackAllowed": false,
  "DefaultBrowserSettingEnabled": false,
  "SplitScreenEnabled": true,
  "VerticalTabsAllowed": true,
  "TrackingPrevention": 3,
  "BlockThirdPartyCookies": true,
  "AutomaticHttpsDefault": 2,
  "AdsSettingForIntrusiveAdsSites": 2,
  "DefaultPopupsSetting": 2,
  "MetricsReportingEnabled": false,
  "SearchSuggestEnabled": false,
  "AlternateErrorPagesEnabled": false,
  "NetworkPredictionOptions": 2,
  "Edge3PSerpTelemetryEnabled": false,
  "EdgeAssetDeliveryServiceEnabled": false,
  "CopilotCDPPageContext": false,
  "EdgeEntraCopilotPageContext": false,
  "BackgroundModeEnabled": false,
  "EdgeCollectionsEnabled": false,
  "EdgeFollowEnabled": false,
  "WalletDonationEnabled": false,
  "EdgeEnhanceImagesEnabled": false,
  "EdgeManagementEnabled": false,
  "PaymentMethodQueryEnabled": false,
  "AutofillAddressEnabled": false,
  "AutofillCreditCardEnabled": false,
  "ExtensionInstallForcelist": [
    "cimighlppcgcoapaliogpjjdehbnofhn;https://edge.microsoft.com/extensionwebstorebase/v1/crx"
  ],
  "3rdparty": {
    "extensions": {
      "cimighlppcgcoapaliogpjjdehbnofhn": {
        "defaultFiltering": "complete",
        "disableFirstRunPage": true,
        "rulesets": ["+urlhaus-1"]
      }
    }
  }
}
EOF

echo 'Edge: managed policies in place; restart Edge to apply.'